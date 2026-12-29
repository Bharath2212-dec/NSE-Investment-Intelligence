"""Quota-aware NSE quote snapshots for the public terminal.

This is a polling snapshot feed, not a websocket or exchange-certified real-time feed.
No quote values are published unless explicit redistribution permission is configured.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

API_URL = "https://api.twelvedata.com/quote"
DEFAULT_SYMBOLS = ["RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY"]
MAX_SYMBOLS = 8
TIMEOUT = 12


def market_is_open(now: datetime | None = None) -> bool:
    local = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo("Asia/Kolkata"))
    return local.weekday() < 5 and time(9, 15) <= local.time().replace(tzinfo=None) <= time(15, 30)


def symbols_from_env() -> list[str]:
    raw = os.getenv("NSE_LIVE_SYMBOLS") or ",".join(DEFAULT_SYMBOLS)
    result = []
    for value in raw.split(","):
        symbol = value.strip().upper()
        if symbol and symbol.replace("-", "").isalnum() and symbol not in result:
            result.append(symbol)
    return result[:MAX_SYMBOLS]


def fetch_quote(symbol: str, api_key: str) -> dict:
    response = requests.get(
        API_URL,
        params={"symbol": symbol, "exchange": "NSE", "apikey": api_key},
        timeout=TIMEOUT,
        headers={"User-Agent": "NSE-Investment-Intelligence/1.0"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or payload.get("status") == "error" or payload.get("code"):
        message = payload.get("message", "Provider returned an invalid quote") if isinstance(payload, dict) else "Invalid quote payload"
        raise ValueError(str(message)[:180])
    price = float(payload.get("close") or payload.get("price") or 0)
    if price <= 0:
        raise ValueError("Provider did not return a positive quote price")
    previous = payload.get("previous_close")
    change = payload.get("change")
    pct = payload.get("percent_change")
    return {
        "symbol": symbol,
        "name": payload.get("name") or symbol,
        "exchange": payload.get("exchange") or "NSE",
        "currency": payload.get("currency") or "INR",
        "price": price,
        "previous_close": float(previous) if previous not in (None, "") else None,
        "change": float(change) if change not in (None, "") else None,
        "change_pct": float(pct) if pct not in (None, "") else None,
        "open": _number(payload.get("open")),
        "high": _number(payload.get("high")),
        "low": _number(payload.get("low")),
        "volume": _number(payload.get("volume")),
        "provider_datetime": payload.get("datetime"),
        "provider_timestamp": _number(payload.get("timestamp")),
        "history": [],
    }


def _number(value):
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _history(previous: dict, quotes: list[dict], generated_at: str) -> None:
    old = {item.get("symbol"): item for item in previous.get("quotes", []) if isinstance(item, dict)}
    for quote in quotes:
        prior = old.get(quote["symbol"], {})
        points = list(prior.get("history") or [])
        point = {"timestamp": quote.get("provider_datetime") or generated_at, "price": quote["price"]}
        if not points or points[-1].get("timestamp") != point["timestamp"]:
            points.append(point)
        quote["history"] = points[-200:]


def build_report(previous_path: Path | None = None) -> dict:
    now = datetime.now(timezone.utc)
    generated = now.isoformat()
    allowed = os.getenv("NSE_MARKET_DATA_PUBLIC_DISPLAY_ALLOWED", "").strip().lower() in {"1", "true", "yes"}
    api_key = os.getenv("TWELVE_DATA_API_KEY", "").strip()
    is_open = market_is_open(now)
    report = {
        "schema_version": 1,
        "source": "Twelve Data",
        "status": "market_closed" if not is_open else "awaiting_credentials",
        "price_mode": "provider_quote_polling_snapshot",
        "generated_at_utc": generated,
        "market_timezone": "Asia/Kolkata",
        "market_open": is_open,
        "redistribution_allowed": allowed,
        "polling_interval_minutes": 15,
        "symbols_requested": symbols_from_env(),
        "quotes": [],
        "errors": [],
        "message": "Provider quote timestamps and exchange delays depend on the account plan. This is not an exchange-certified websocket feed.",
    }
    if not allowed:
        report["status"] = "awaiting_redistribution_permission"
        report["message"] = "Prices are withheld until public redistribution rights are confirmed and NSE_MARKET_DATA_PUBLIC_DISPLAY_ALLOWED is enabled."
        return report
    if not is_open:
        return report
    if not api_key:
        report["status"] = "awaiting_credentials"
        report["message"] = "Add TWELVE_DATA_API_KEY to repository Actions secrets."
        return report

    quotes = []
    for symbol in symbols_from_env():
        try:
            quotes.append(fetch_quote(symbol, api_key))
        except (requests.RequestException, ValueError, TypeError) as exc:
            report["errors"].append({"symbol": symbol, "error": str(exc)[:180]})
    previous = {}
    if previous_path and previous_path.exists():
        try:
            previous = json.loads(previous_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previous = {}
    _history(previous, quotes, generated)
    report["quotes"] = quotes
    report["status"] = "quotes_available" if quotes else "provider_error"
    report["symbols_returned"] = len(quotes)
    if report["errors"]:
        report["message"] = "Some symbols could not be quoted; see per-symbol errors. No missing price is estimated."
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="output/live_market_data.json")
    parser.add_argument("--previous", default=None)
    args = parser.parse_args()
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    previous = Path(args.previous) if args.previous else None
    report = build_report(previous)
    out.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Live market snapshot status={report['status']} quotes={len(report['quotes'])}")


if __name__ == "__main__":
    main()
