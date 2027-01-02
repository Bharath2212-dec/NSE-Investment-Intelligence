#!/usr/bin/env python3
"""Optional OpenRouter free-model research commentary for NSE evidence briefs.

This is a non-blocking enrichment layer. Python remains the source of all
financial calculations and deterministic risk gates. The script makes at most
one batched request per workflow run, caches the response, and never sends
credentials or raw documents. No key means a clean disabled status.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path

import requests

API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "openrouter/free"
MAX_SYMBOLS = 12
TIMEOUT = 45

def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default

def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

def build_input(payload):
    debates = payload.get("bull_bear", {}).get("debates", [])
    selected = []
    for row in debates[:MAX_SYMBOLS]:
        selected.append({
            "symbol": str(row.get("symbol", ""))[:24],
            "as_of": row.get("as_of"),
            "bull_evidence": [str(x)[:240] for x in row.get("bull_case", [])[:5]],
            "bear_evidence": [str(x)[:240] for x in row.get("bear_case", [])[:5]],
            "deterministic_judge": row.get("judge"),
            "coverage_note": str(row.get("data_note", ""))[:240],
        })
    return selected

def enrich(payload, api_key=None, cache_dir=Path("data/openrouter/cache"), session=requests):
    key = api_key or os.getenv("OPENROUTER_API_KEY", "")
    rows = build_input(payload)
    result = {
        "provider": "OpenRouter",
        "model_requested": MODEL,
        "status": "disabled_no_api_key" if not key else ("no_evidence_to_summarise" if not rows else "pending"),
        "model_used": None,
        "summary": None,
        "symbols_included": [r["symbol"] for r in rows],
        "cached": False,
        "note": "Optional AI commentary only. Deterministic NSE calculations and risk controls remain authoritative."
    }
    if not key or not rows:
        return result
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    cache_path = Path(cache_dir) / f"{digest}.json"
    cached = load_json(cache_path, None)
    if isinstance(cached, dict) and cached.get("summary"):
        result.update(cached)
        result["cached"] = True
        return result

    prompt = (
        "You are an evidence summariser for an NSE equity research dashboard. "
        "Use only the supplied evidence. Do not invent facts, prices, financial figures, "
        "events, sources, counterparties, or forecasts. Do not issue buy/sell instructions. "
        "For each symbol, state the strongest supplied bull evidence, strongest supplied bear "
        "evidence, key missing evidence, and a neutral one-sentence synthesis. If evidence is "
        "thin, say so. Return concise plain text, maximum 180 words total.\n\n"
        + json.dumps(rows, ensure_ascii=False)
    )
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Be conservative, factual, concise, and strictly evidence-bound."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "max_tokens": 420,
    }
    try:
        response = session.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://bharath2212-dec.github.io/NSE-Investment-Intelligence/",
                "X-Title": "NSE Investment Intelligence",
            },
            json=body,
            timeout=TIMEOUT,
        )
        if response.status_code == 429:
            result["status"] = "quota_limited_fallback"
            result["note"] += " OpenRouter free quota/rate limit reached; deterministic research remains available."
            return result
        response.raise_for_status()
        data = response.json()
        choices = data.get("choices") or []
        text = choices[0].get("message", {}).get("content") if choices else None
        if not isinstance(text, str) or not text.strip():
            raise ValueError("OpenRouter returned no text content")
        # Strip control characters and enforce a small output bound before publication.
        summary = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text).strip()[:4000]
        result.update({
            "status": "available",
            "model_used": data.get("model"),
            "summary": summary,
            "cached": False,
            "note": result["note"] + " AI text is unverified commentary, not a financial signal."
        })
        save_json(cache_path, result)
        return result
    except requests.RequestException as exc:
        result["status"] = "provider_error_fallback"
        result["note"] += f" OpenRouter request failed ({type(exc).__name__}); deterministic research remains available."
        return result
    except (ValueError, KeyError, TypeError):
        result["status"] = "invalid_provider_response_fallback"
        result["note"] += " OpenRouter response could not be validated; deterministic research remains available."
        return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/ai_investment_intelligence.json")
    parser.add_argument("--output", default="output/openrouter_research.json")
    parser.add_argument("--cache-dir", default="data/openrouter/cache")
    args = parser.parse_args()
    source = Path(args.input)
    payload = load_json(source, {})
    if not isinstance(payload, dict):
        payload = {}
    result = enrich(payload, cache_dir=Path(args.cache_dir))
    save_json(Path(args.output), result)
    print("OpenRouter enrichment:", result["status"], "symbols:", len(result["symbols_included"]), "cached:", result["cached"])

if __name__ == "__main__":
    main()
