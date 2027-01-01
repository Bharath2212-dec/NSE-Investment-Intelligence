"""Read-only OpenBB router for the NSE NEXUS static research terminal.

By default the router reads the public GitHub Pages JSON payloads. Set
NSE_DATA_DIR to a local directory containing terminal_derivatives.json,
terminal_universe.json and terminal_research.json to use a local snapshot.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import requests
from fastapi import APIRouter, HTTPException, Query

router = APIRouter()
DEFAULT_BASE_URL = "https://bharath2212-dec.github.io/NSE-Investment-Intelligence"
TIMEOUT_SECONDS = 20


def _load_payload(filename: str) -> dict[str, Any]:
    local_dir = os.environ.get("NSE_DATA_DIR", "").strip()
    if local_dir:
        path = Path(local_dir) / filename
        if path.is_file():
            try:
                import json
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise HTTPException(status_code=503, detail=f"Local NSE payload invalid: {filename}: {exc}") from exc

    base_url = os.environ.get("NSE_TERMINAL_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    try:
        response = requests.get(f"{base_url}/{filename}", timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise HTTPException(status_code=503, detail=f"NSE terminal payload unavailable: {filename}: {exc}") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail=f"Unexpected NSE payload schema: {filename}")
    return payload


def _filtered(rows: list[dict[str, Any]], symbol: str | None, limit: int) -> list[dict[str, Any]]:
    wanted = (symbol or "").strip().upper()
    selected = [
        row for row in rows
        if isinstance(row, dict) and (not wanted or str(row.get("symbol", "")).upper() == wanted)
    ]
    return selected[:limit]


@router.get("/health")
def nse_health() -> dict[str, Any]:
    """Report whether the published NSE research payloads can be reached."""
    derivatives = _load_payload("terminal_derivatives.json")
    futures = derivatives.get("futures", [])
    status = derivatives.get("fo_status", [])
    return {
        "status": "available" if isinstance(futures, list) else "invalid_payload",
        "provider": "NSE NEXUS / official NSE EOD F&O bhavcopy",
        "mode": "read_only",
        "futures_rows": len(futures) if isinstance(futures, list) else 0,
        "source_status": status[0].get("status") if status and isinstance(status[0], dict) else "unknown",
        "data_as_of": status[0].get("trading_date") if status and isinstance(status[0], dict) else None,
        "paid_credentials_required": False,
        "live_quotes": False,
    }


@router.get("/futures")
def nse_futures(
    symbol: str | None = Query(default=None, description="Exact NSE underlying symbol"),
    positioning: str | None = Query(default=None, description="LONG BUILD-UP, SHORT BUILD-UP, SHORT COVERING or LONG UNWINDING"),
    instrument_type: str | None = Query(default=None, description="IDF index future or STF stock future"),
    expiry: str | None = Query(default=None, description="Contract expiry date"),
    limit: int = Query(default=500, ge=1, le=5000),
) -> dict[str, Any]:
    """Search NSE index and stock futures contracts with EOD price and OI positioning."""
    payload = _load_payload("terminal_derivatives.json")
    rows = payload.get("futures", [])
    if not isinstance(rows, list):
        raise HTTPException(status_code=502, detail="Futures payload has invalid schema")
    result = _filtered(rows, symbol, 5000)
    if positioning:
        result = [x for x in result if str(x.get("futures_positioning", "")).upper() == positioning.strip().upper()]
    if instrument_type:
        result = [x for x in result if str(x.get("instrument_type", "")).upper() == instrument_type.strip().upper()]
    if expiry:
        result = [x for x in result if str(x.get("expiry", ""))[:10] == expiry.strip()[:10]]
    return {
        "provider": "NSE official EOD F&O UDiFF bhavcopy",
        "data_as_of": result[0].get("data_as_of") if result else None,
        "count": len(result),
        "limit": limit,
        "results": result[:limit],
        "interpretation": "EOD price and open-interest positioning proxy; not live order flow or a trade instruction.",
    }


@router.get("/futures/summary")
def nse_futures_summary() -> dict[str, Any]:
    """Summarise futures positioning by long/short build-up and instrument class."""
    payload = _load_payload("terminal_derivatives.json")
    rows = payload.get("futures", [])
    if not isinstance(rows, list):
        raise HTTPException(status_code=502, detail="Futures payload has invalid schema")
    positions: dict[str, int] = {}
    classes: dict[str, int] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        label = str(row.get("futures_positioning") or "UNCLASSIFIED")
        cls = str(row.get("contract_class") or row.get("instrument_type") or "UNKNOWN")
        positions[label] = positions.get(label, 0) + 1
        classes[cls] = classes.get(cls, 0) + 1
    status = payload.get("fo_status", [])
    return {
        "data_as_of": status[0].get("trading_date") if status and isinstance(status[0], dict) else None,
        "contracts": len(rows),
        "positioning_counts": positions,
        "contract_class_counts": classes,
        "method": "Price change versus open-interest change on official NSE EOD futures records.",
        "caution": "A positioning label is descriptive, not a forecast. Review expiry, liquidity, basis and risk before any decision.",
    }


@router.get("/options/open-interest")
def nse_options_open_interest(
    symbol: str | None = Query(default=None),
    expiry: str | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=5000),
) -> dict[str, Any]:
    """Read NSE option open-interest-by-strike rows from the same EOD F&O source."""
    payload = _load_payload("terminal_derivatives.json")
    rows = payload.get("oi", [])
    if not isinstance(rows, list):
        raise HTTPException(status_code=502, detail="Options OI payload has invalid schema")
    result = _filtered(rows, symbol, 5000)
    if expiry:
        result = [x for x in result if str(x.get("expiry", ""))[:10] == expiry.strip()[:10]]
    return {"count": len(result), "results": result[:limit], "data_as_of": result[0].get("trading_date") if result else None}


@router.get("/market/universe")
def nse_market_universe(
    symbol: str | None = Query(default=None),
    asset_class: str | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=5000),
) -> dict[str, Any]:
    """Search the published NSE cash and futures instrument universe."""
    payload = _load_payload("terminal_universe.json")
    rows = payload.get("universe", [])
    if not isinstance(rows, list):
        raise HTTPException(status_code=502, detail="Market universe payload has invalid schema")
    result = _filtered(rows, symbol, 5000)
    if asset_class:
        result = [x for x in result if str(x.get("asset_class", "")).upper() == asset_class.strip().upper()]
    return {"count": len(result), "results": result[:limit]}


@router.get("/research/company/{symbol}")
def nse_company_research(symbol: str) -> dict[str, Any]:
    """Return the available published fundamentals record for an NSE symbol."""
    payload = _load_payload("terminal_research.json")
    fundamentals = payload.get("fundamentals", {})
    companies = fundamentals.get("companies", {}) if isinstance(fundamentals, dict) else {}
    key = symbol.strip().upper()
    record = companies.get(key) if isinstance(companies, dict) else None
    if record is None:
        raise HTTPException(status_code=404, detail=f"No published fundamentals record for {key}")
    return {"symbol": key, "record": record, "source_status": fundamentals.get("status", "unknown")}


__all__ = ["router"]
