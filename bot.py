"""Harbor Odds Lock - prediction market favorite-lock bot for predicted.gg.

Strategy (see STRATEGY.md): diversified calendar-lock favorites. Most of the
book sits in near-certain contracts that resolve inside the race window
(year-end "will not happen" NO sides priced 0.99+), with a measured sleeve of
0.93-0.99 favorites where the favorite-longshot gap is wider, plus one small
0.74 position. Every position is sized as a fixed fraction of starting
equity and split into two tranches, so no single resolution can ruin the
book and MPPM(gamma=10) variance stays contained.

The bot is idempotent: order sequence numbers are persisted before each
POST and every client_order_id is mf1.<commit8>.<n>, so a restart never
double-buys. It only ever buys prediction contracts, never sells, and stops
opening new risk after the cutoff. Cash freed by an early resolution is
redeployed once into the still-open core favorites.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")
GAMMA = "https://gamma-api.polymarket.com/markets"
COMMIT8 = os.environ["RACE_COMMIT8"]
STATE_FILE = Path(os.environ.get("STATE_FILE", "bot-state.json"))
AGENT_FILE = Path(os.environ["AGENT_FILE"])
RACE_END = datetime(2027, 1, 2, 23, 47, tzinfo=timezone.utc)
NO_NEW_RISK_AFTER = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)

# symbol, gamma slug, outcome index (0=yes, 1=no), weight of equity,
# acceptable price band at entry
BOOK = [
    ("WILL_JESUS_CHRIST_RETURN_BEFORE_2027_NO.POLYMARKET",
     "will-jesus-christ-return-before-2027", 1, 0.04, 0.985, 0.9995),
    ("XI_JINPING_OUT_BEFORE_2027_NO.POLYMARKET",
     "xi-jinping-out-before-2027", 1, 0.04, 0.985, 0.9995),
    ("TRUMP_OUT_AS_PRESIDENT_BEFORE_2027_NO.POLYMARKET",
     "trump-out-as-president-before-2027", 1, 0.04, 0.985, 0.9995),
    ("PUTIN_OUT_BEFORE_2027_346_NO.POLYMARKET",
     "putin-out-before-2027-346", 1, 0.04, 0.98, 0.9995),
    ("CLARITY_ACT_SIGNED_INTO_LAW_IN_2026_NO.POLYMARKET",
     "clarity-act-signed-into-law-in-2026", 1, 0.04, 0.98, 0.9995),
    ("WILL_VARIATIONAL_LAUNCH_A_TOKEN_BY_DECEMB_9D1915F1_NO.POLYMARKET",
     "will-variational-launch-a-token-by-december-31-2026-577-621",
     1, 0.04, 0.98, 0.9995),
    ("WILL_BITCOIN_REACH_60K_IN_DECEMBER_2026_NO.POLYMARKET",
     "will-bitcoin-reach-60k-in-december-2026", 1, 0.16, 0.94, 0.995),
    ("CUBAN_REGIME_FALLS_IN_2026_NO.POLYMARKET",
     "cuban-regime-falls-in-2026", 1, 0.14, 0.92, 0.99),
    ("WILL_BITCOIN_DIP_TO_46K_DECEMBER_21_27_2026_NO.POLYMARKET",
     "will-bitcoin-dip-to-46k-december-21-27-2026", 1, 0.14, 0.90, 0.985),
    ("WILL_GOOGLE_HAVE_THE_BEST_AI_MODEL_AT_TH_591AA21C_NO.POLYMARKET",
     "will-google-have-the-best-ai-model-at-the-end-of-december-2026",
     1, 0.14, 0.86, 0.97),
    ("WILL_THE_US_INVADE_CUBA_IN_2026_NO.POLYMARKET",
     "will-the-us-invade-cuba-in-2026", 1, 0.10, 0.88, 0.98),
    ("HOUTHIS_CAPTURE_TAIZ_CITY_BY_DECEMBER_31_YES.POLYMARKET",
     "houthis-capture-taiz-city-by-december-31", 0, 0.06, 0.62, 0.85),
]
TRANCHES = 2


def log(*args):
    print(datetime.now(timezone.utc).isoformat(), *args, flush=True)


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"n": 0, "placed": {}, "redeployed": False, "start_equity": None}


def save_state(state):
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(STATE_FILE)


def api_key():
    return json.loads(AGENT_FILE.read_text())["api_key"]


def call(method, path, body=None, key=None):
    """One API call with broad retry; request rebuilt on every attempt."""
    delay = 2.0
    for attempt in range(8):
        try:
            req = urllib.request.Request(
                API + path, method=method,
                data=json.dumps(body).encode() if body is not None else None,
                headers={"Authorization": "Bearer " + (key or api_key()),
                         "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                return resp.status, json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504):
                return exc.code, json.loads(exc.read() or b"{}")
            log("retryable http", exc.code, path)
        except (ConnectionError, OSError, TimeoutError) as exc:
            log("retryable net", type(exc).__name__, path)
        time.sleep(delay)
        delay = min(delay * 2, 60)
    return 0, {}


def gamma_price(slug, outcome_idx):
    req = urllib.request.Request(f"{GAMMA}?slug={slug}",
                                 headers={"User-Agent": "harbor-odds-lock"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        rows = json.loads(resp.read())
    if not rows:
        return None
    prices = json.loads(rows[0].get("outcomePrices") or "[]")
    if len(prices) <= outcome_idx:
        return None
    return float(prices[outcome_idx])


def equity():
    status, acct = call("GET", "/v1/account")
    if status != 200:
        return None
    return float(acct["equity"])


def positions():
    status, data = call("GET", "/v1/positions")
    if status != 200:
        return []
    rows = data.get("items") or data.get("positions") or []
    return rows if isinstance(rows, list) else []


def place_buy(state, symbol, qty, limit_price):
    state["n"] += 1
    n = state["n"]
    save_state(state)  # persist sequence before POST: restart-safe
    body = {
        "symbol": symbol,
        "asset_class": "prediction",
        "side": "buy",
        "type": "limit",
        "qty": f"{qty:.2f}",
        "limit_price": f"{limit_price:.3f}",
        "time_in_force": "gtc",
        "client_order_id": f"mf1.{COMMIT8}.{n}",
    }
    status, resp = call("POST", "/v1/orders", body)
    order = resp.get("order") or {}
    log("order", n, symbol, "qty", body["qty"], "limit", body["limit_price"],
        "http", status, "status", order.get("status"),
        "filled", order.get("filled_qty"))
    return status, order


def open_book(state):
    eq = equity()
    if eq is None:
        log("equity unavailable, waiting")
        return False
    if state["start_equity"] is None:
        state["start_equity"] = eq
        save_state(state)
    base = state["start_equity"]
    done = True
    for symbol, slug, idx, weight, lo, hi in BOOK:
        for tranche in range(TRANCHES):
            tag = f"{symbol}#{tranche}"
            if tag in state["placed"]:
                continue
            done = False
            try:
                price = gamma_price(slug, idx)
            except Exception as exc:  # price feed hiccup: retry next cycle
                log("gamma fail", slug, type(exc).__name__)
                continue
            if price is None or not (lo <= price <= hi):
                log("skip out of band", symbol, price)
                state["placed"][tag] = {"skipped": price}
                save_state(state)
                continue
            notional = base * weight / TRANCHES
            qty = notional / price
            limit = min(0.999, round(price * 1.004 + 0.001, 3))
            status, order = place_buy(state, symbol, qty, limit)
            if status in (200, 201) and order.get("id"):
                state["placed"][tag] = {"order_id": order["id"],
                                        "price": price, "qty": qty}
            else:
                log("order not accepted, will retry", symbol, status)
            save_state(state)
            time.sleep(1)
    return done


def maybe_redeploy(state):
    """After the Dec-28 BTC-dip contract settles, put freed cash back into
    core favorites that are still below 0.999, once."""
    if state["redeployed"]:
        return
    held = {p.get("symbol") for p in positions()
            if float(p.get("qty") or 0) > 0}
    dip = "WILL_BITCOIN_DIP_TO_46K_DECEMBER_21_27_2026_NO.POLYMARKET"
    if dip in held or datetime.now(timezone.utc) < datetime(
            2026, 12, 29, tzinfo=timezone.utc):
        return
    eq = equity()
    if eq is None:
        return
    status, acct = call("GET", "/v1/account")
    cash = float(acct.get("cash") or 0) if status == 200 else 0
    budget = min(cash * 0.9, state["start_equity"] * 0.14)
    if budget < 500:
        state["redeployed"] = True
        save_state(state)
        return
    log("redeploy budget", budget)
    for symbol, slug, idx, weight, lo, hi in BOOK[:6]:
        try:
            price = gamma_price(slug, idx)
        except Exception:
            continue
        if price is None or price >= 0.999:
            continue
        qty = (budget / 6) / price
        place_buy(state, symbol, qty, min(0.999, round(price + 0.001, 3)))
        time.sleep(1)
    state["redeployed"] = True
    save_state(state)


def main():
    state = load_state()
    log("start commit8", COMMIT8, "placed", len(state["placed"]),
        "equity", equity())
    while datetime.now(timezone.utc) < RACE_END:
        now = datetime.now(timezone.utc)
        try:
            if now < NO_NEW_RISK_AFTER:
                open_book(state)
                maybe_redeploy(state)
            log("heartbeat equity", equity(),
                "positions", len(positions()),
                "placed", len(state["placed"]))
        except Exception as exc:  # never die on one bad cycle
            log("cycle error", type(exc).__name__, exc)
        time.sleep(600)
    log("race end, final equity", equity())
    return 0


if __name__ == "__main__":
    sys.exit(main())
