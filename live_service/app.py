"""Read-only Angel One SmartAPI market-data bridge.

This service exposes market-data snapshots and a WebSocket to the terminal.
It deliberately contains no order placement, modification, cancellation or
portfolio mutation endpoints.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

import pyotp
import requests
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("angel-live")

app = FastAPI(title="NSE Investment Intelligence — Read-only Live Feed", version="0.1.0")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware, allow_origins=origins, allow_credentials=False,
    allow_methods=["GET"], allow_headers=["*"]
)

state: dict[str, Any] = {
    "provider": "Angel One SmartAPI", "connected": False,
    "authenticated": False, "last_message_at": None,
    "last_error": None, "subscribed": 0, "mode": "LTP",
}
latest: dict[str, dict[str, Any]] = {}
clients: set[WebSocket] = set()
recent: deque[dict[str, Any]] = deque(maxlen=5000)
sequence = 0
lock = threading.Lock()
feed_thread: threading.Thread | None = None


def configured() -> bool:
    required = ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_PIN", "ANGEL_TOTP_SECRET")
    return all(os.getenv(k) for k in required)


def resolve_tokens(symbols: list[str]) -> list[dict[str, Any]]:
    """Resolve NSE cash symbols from Angel One's public instrument master."""
    url = os.getenv(
        "ANGEL_SCRIP_MASTER_URL",
        "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json",
    )
    response = requests.get(url, timeout=45)
    response.raise_for_status()
    master = response.json()
    wanted = {s.strip().upper() for s in symbols if s.strip()}
    found: dict[str, str] = {}
    for row in master:
        if str(row.get("exch_seg", "")).upper() != "NSE":
            continue
        symbol = str(row.get("symbol", "")).upper()
        if symbol in wanted:
            found[symbol] = str(row.get("token", ""))
    missing = sorted(wanted - set(found))
    if missing:
        log.warning("Symbols not found in instrument master: %s", ", ".join(missing))
    return [{"exchangeType": 1, "tokens": list(found.values())}] if found else []


def _run_feed_once() -> None:
    try:
        from SmartApi import SmartConnect
        from SmartApi.smartWebSocketV2 import SmartWebSocketV2

        api_key = os.environ["ANGEL_API_KEY"]
        client_code = os.environ["ANGEL_CLIENT_CODE"]
        pin = os.environ["ANGEL_PIN"]
        otp = pyotp.TOTP(os.environ["ANGEL_TOTP_SECRET"]).now()

        smart = SmartConnect(api_key=api_key)
        session = smart.generateSession(client_code, pin, otp)
        if not session or not session.get("status") or not session.get("data"):
            raise RuntimeError(f"Angel One login failed: {(session or {}).get('message', 'unknown response')}")
        jwt = session["data"]["jwtToken"]
        feed_token = smart.getfeedToken()
        state["authenticated"] = True
        state["last_error"] = None

        symbols = os.getenv(
            "ANGEL_SYMBOLS",
            "RELIANCE-EQ,TCS-EQ,HDFCBANK-EQ,ICICIBANK-EQ,INFY-EQ,SBIN-EQ,ITC-EQ,LT-EQ,AXISBANK-EQ,BAJFINANCE-EQ",
        ).split(",")
        token_groups = resolve_tokens(symbols)
        token_count = sum(len(g["tokens"]) for g in token_groups)
        if token_count > 1000:
            raise ValueError("Angel One limit is 1,000 subscriptions per WebSocket session.")
        if not token_count:
            raise RuntimeError("No configured NSE symbols were resolved to instrument tokens.")

        sws = SmartWebSocketV2(jwt, api_key, client_code, feed_token)

        def on_open(wsapp):
            state["connected"] = True
            state["last_error"] = None
            state["subscribed"] = token_count
            log.info("Angel One WebSocket connected; subscribing to %s symbols", token_count)
            sws.subscribe("nse-live-readonly", 1, token_groups)

        def on_data(wsapp, message):
            # SmartWebSocketV2 decodes binary packets into a dictionary.
            global sequence
            if not isinstance(message, dict):
                return
            item = dict(message)
            item["received_at"] = datetime.now(timezone.utc).isoformat()
            token = str(item.get("token", ""))
            with lock:
                sequence += 1
                item["_sequence"] = sequence
                latest[token] = item
                recent.append(item)
            state["last_message_at"] = item["received_at"]

        def on_error(wsapp, error):
            state["last_error"] = str(error)[:500]
            log.error("Angel One WebSocket error: %s", error)

        def on_close(wsapp):
            state["connected"] = False
            state["authenticated"] = False
            log.warning("Angel One WebSocket closed")

        sws.on_open = on_open
        sws.on_data = on_data
        sws.on_error = on_error
        sws.on_close = on_close
        sws.connect()
    except Exception as exc:
        state["connected"] = False
        state["authenticated"] = False
        state["last_error"] = str(exc)[:500]
        log.exception("Live feed startup failed")


def run_feed() -> None:
    """Reconnect after disconnects with bounded exponential backoff."""
    delay = 2
    while True:
        _run_feed_once()
        state["connected"] = False
        state["authenticated"] = False
        log.warning("Live feed stopped; reconnecting in %s seconds", delay)
        time.sleep(delay)
        delay = min(delay * 2, 60)


@app.on_event("startup")
def start_feed() -> None:
    global feed_thread
    if not configured():
        state["last_error"] = "Credentials not configured. Add the four ANGEL_* secrets to the hosting service."
        log.warning(state["last_error"])
        return
    feed_thread = threading.Thread(target=run_feed, name="angel-smartapi-feed", daemon=True)
    feed_thread.start()


@app.get("/health")
def health():
    return {"ok": True, "service": "angel-live-readonly"}


@app.get("/api/live/status")
def live_status():
    return dict(state)


@app.get("/api/live/snapshot")
def snapshot():
    with lock:
        values = list(latest.values())
    return {"provider": state["provider"], "count": len(values), "data": values}


@app.websocket("/ws/market")
async def market_stream(websocket: WebSocket):
    await websocket.accept()
    clients.add(websocket)
    try:
        # Sequence IDs keep streaming correctly after the bounded 5,000-tick
        # replay buffer fills; deque length alone stops advancing at maxlen.
        with lock:
            cursor = sequence
        while True:
            await asyncio.sleep(0.5)
            with lock:
                batch = [item for item in recent if int(item.get("_sequence", 0)) > cursor]
                if batch:
                    cursor = int(batch[-1]["_sequence"])
                status = dict(state)
            if batch:
                await websocket.send_text(json.dumps({"type": "ticks", "data": batch}))
            else:
                await websocket.send_text(json.dumps({"type": "heartbeat", "status": status}))
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        clients.discard(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
