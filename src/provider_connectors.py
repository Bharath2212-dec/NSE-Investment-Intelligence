"""Optional, quota-aware market-data provider diagnostics for the NSE terminal.

The official NSE pipeline remains the source of record. Third-party feeds are
probed only when credentials are configured, and their data is never published
to the public dashboard by this module.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

TIMEOUT = 12
PROBE_SYMBOL = os.getenv("NSE_PROVIDER_PROBE_SYMBOL", "RELIANCE")
OUT = Path("output")


def _request(url: str, params: dict, required: str) -> tuple[bool, str]:
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT, headers={"User-Agent": "NSE-Investment-Intelligence/1.0"})
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            return False, "Provider returned an unexpected JSON structure"
        if payload.get("status") == "error" or payload.get("Error Message") or payload.get("Note"):
            message = payload.get("message") or payload.get("Error Message") or payload.get("Note") or "Provider returned an error"
            return False, str(message)[:220]
        if required == "twelve_data" and not (payload.get("values") and payload.get("meta")):
            return False, "No NSE time-series values returned for probe symbol"
        if required == "finnhub" and not (isinstance(payload.get("c"), (int, float)) and payload.get("c", 0) > 0):
            return False, "No valid quote returned for NSE probe symbol"
        if required == "alpha_vantage" and not payload.get("Global Quote", {}).get("05. price"):
            return False, "No Indian-market Global Quote returned (or free quota exhausted)"
        return True, "NSE probe returned usable market data"
    except requests.RequestException as exc:
        return False, f"Request failed: {type(exc).__name__}"
    except (ValueError, TypeError):
        return False, "Provider returned non-JSON data"


def provider_checks() -> list[dict]:
    checks = []
    key = os.getenv("TWELVE_DATA_API_KEY", "").strip()
    if key:
        ok, note = _request("https://api.twelvedata.com/time_series", {
            "symbol": PROBE_SYMBOL, "exchange": "NSE", "interval": "1day",
            "outputsize": 1, "apikey": key,
        }, "twelve_data")
        checks.append({"provider": "Twelve Data", "configured": True, "probe": "XNSE daily history", "probe_ok": ok, "status": "connected" if ok else "check_required", "note": note, "public_display_allowed": False})
    else:
        checks.append({"provider": "Twelve Data", "configured": False, "probe": "XNSE daily history", "probe_ok": False, "status": "not_configured", "note": "Add TWELVE_DATA_API_KEY to GitHub Actions secrets.", "public_display_allowed": False})

    key = os.getenv("FINNHUB_API_KEY", "").strip()
    if key:
        ok, note = _request("https://finnhub.io/api/v1/quote", {"symbol": f"{PROBE_SYMBOL}.NS", "token": key}, "finnhub")
        checks.append({"provider": "Finnhub", "configured": True, "probe": "NSE symbol quote coverage", "probe_ok": ok, "status": "connected" if ok else "coverage_or_key_check", "note": note, "public_display_allowed": False})
    else:
        checks.append({"provider": "Finnhub", "configured": False, "probe": "NSE symbol quote coverage", "probe_ok": False, "status": "not_configured", "note": "Add FINNHUB_API_KEY to GitHub Actions secrets; NSE coverage is not assumed.", "public_display_allowed": False})

    key = os.getenv("ALPHAVANTAGE_API_KEY", "").strip()
    if key:
        ok, note = _request("https://www.alphavantage.co/query", {
            "function": "GLOBAL_QUOTE", "symbol": f"{PROBE_SYMBOL}.BSE", "apikey": key,
        }, "alpha_vantage")
        checks.append({"provider": "Alpha Vantage", "configured": True, "probe": "BSE cross-check only (not NSE primary)", "probe_ok": ok, "status": "connected" if ok else "coverage_or_quota_check", "note": note, "public_display_allowed": False})
    else:
        checks.append({"provider": "Alpha Vantage", "configured": False, "probe": "Indian-market symbol coverage", "probe_ok": False, "status": "not_configured", "note": "Add ALPHAVANTAGE_API_KEY to GitHub Actions secrets; free-tier quota is restrictive.", "public_display_allowed": False})

    # yfinance is deliberately not probed in CI: it is unofficial, has no
    # dependable published quota, and is unsuitable as a production source.
    checks.append({"provider": "yfinance / Yahoo Finance", "configured": False, "probe": "Not probed", "probe_ok": False, "status": "research_only", "note": "Unofficial fallback only; not used as a production price source.", "public_display_allowed": False})
    return checks


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    checks = provider_checks()
    configured = sum(bool(x["configured"]) for x in checks)
    connected = sum(x["status"] == "connected" for x in checks)
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "primary_source": "Official NSE pipeline",
        "status": "connected" if connected else ("configured_not_verified" if configured else "awaiting_credentials"),
        "configured_providers": configured,
        "verified_connections": connected,
        "providers": checks,
        "policy": "Third-party data is not published or allowed to overwrite NSE records. Confirm provider licence and redistribution rights before enabling public display.",
    }
    (OUT / "provider_status.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Provider diagnostics: {connected} verified connections / {configured} configured providers")


if __name__ == "__main__":
    main()
