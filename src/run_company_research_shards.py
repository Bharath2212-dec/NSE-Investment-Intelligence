#!/usr/bin/env python3
"""Run company research in isolated, resumable shards and merge successful results."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default

def run(output_dir):
    out = Path(output_dir)
    coverage = out / "company_data_coverage.json"
    if not coverage.is_file():
        raise SystemExit("company_data_coverage.json is required before sharded acquisition.")
    root = Path("data/company_online_research")
    shards_root = root / "shards"
    shard_count = max(1, int(os.environ.get("COMPANY_RESEARCH_SHARDS", "16")))
    parallelism = max(1, min(shard_count, int(os.environ.get("COMPANY_RESEARCH_SHARD_PARALLELISM", "4"))))
    refresh_limit = max(1, int(os.environ.get("COMPANY_RESEARCH_REFRESH_LIMIT", "250")))
    search_workers = max(1, min(8, int(os.environ.get("COMPANY_RESEARCH_SHARD_SEARCH_WORKERS", "4"))))
    base_cache_path = root / "cache" / "issuer_research.json"
    base_cache = read_json(base_cache_path, {})
    shard_specs = []
    for index in range(shard_count):
        folder = shards_root / ("shard-%02d" % index)
        cache_path = folder / "cache" / "issuer_research.json"
        cache = read_json(cache_path, {})
        for symbol, record in base_cache.items():
            owner = int(hashlib.sha256(symbol.encode("utf-8")).hexdigest()[:8], 16) % shard_count
            if owner == index:
                cache.setdefault(symbol, record)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        shard_specs.append((index, folder, cache_path))

    def execute(spec):
        index, folder, cache_path = spec
        shard_out = out / ".company-research-shards" / ("shard-%02d" % index)
        shard_out.mkdir(parents=True, exist_ok=True)
        shutil.copy2(coverage, shard_out / "company_data_coverage.json")
        env = os.environ.copy()
        env["COMPANY_RESEARCH_CACHE_PATH"] = str(cache_path)
        env["COMPANY_RESEARCH_DOCUMENT_DIR"] = str(folder / "documents")
        env["COMPANY_RESEARCH_REFRESH_LIMIT"] = str(refresh_limit)
        env["COMPANY_RESEARCH_SEARCH_WORKERS"] = str(search_workers)
        cmd = [sys.executable, "src/acquire_missing_company_data.py",
               "--output-dir", str(shard_out),
               "--shard-index", str(index), "--shard-count", str(shard_count)]
        result = subprocess.run(cmd, env=env, text=True, capture_output=True)
        (shard_out / "worker.log").write_text(result.stdout + "\\n" + result.stderr, encoding="utf-8")
        if result.returncode:
            raise RuntimeError("shard %d exited %d" % (index, result.returncode))
        return index, read_json(shard_out / "company_online_research.json", {})

    completed, failures = [], []
    with ThreadPoolExecutor(max_workers=parallelism) as pool:
        futures = {pool.submit(execute, spec): spec[0] for spec in shard_specs}
        for future in as_completed(futures):
            index = futures[future]
            try:
                completed.append(future.result())
                print("COMPANY RESEARCH SHARD %d/%d complete" % (index + 1, shard_count))
            except Exception as exc:
                failures.append({"shard": index, "error": str(exc)})
                print("COMPANY RESEARCH SHARD %d/%d failed: %s" % (index + 1, shard_count, exc))

    merged_cache = dict(base_cache)
    merged_companies = {}
    refreshed = 0
    for index, folder, cache_path in shard_specs:
        merged_cache.update(read_json(cache_path, {}))
        shard_out = out / ".company-research-shards" / ("shard-%02d" % index)
        shard_payload = read_json(shard_out / "company_online_research.json", {})
        merged_companies.update(shard_payload.get("companies", {}))
        refreshed += int(shard_payload.get("refreshed_this_run", 0))
    base_cache_path.parent.mkdir(parents=True, exist_ok=True)
    base_cache_path.write_text(json.dumps(merged_cache, ensure_ascii=False), encoding="utf-8")
    merged_companies.update(merged_cache)
    payload = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "shard_count": shard_count,
        "shards_completed": len(completed),
        "shards_failed": failures,
        "refreshed_this_run": refreshed,
        "refresh_limit_per_shard": refresh_limit,
        "companies_with_online_records": sum(bool(x.get("documents")) for x in merged_companies.values()),
        "documents_found": sum(len(x.get("documents", [])) for x in merged_companies.values()),
        "financial_evidence_rows": sum(len(x.get("financial_evidence", [])) for x in merged_companies.values()),
        "companies": merged_companies,
        "source_policy": "Isolated resumable issuer shards; search results are leads and financial evidence remains unverified until period, basis, units and source pages are reviewed."
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "company_online_research.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    summary = {key: value for key, value in payload.items() if key != "companies"}
    (out / "company_online_research_status.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("COMPANY RESEARCH SHARD MERGE:", json.dumps(summary, ensure_ascii=False))
    if failures:
        print("::warning::Some company research shards failed; successful shard caches were preserved for retry.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    run(parser.parse_args().output_dir)
