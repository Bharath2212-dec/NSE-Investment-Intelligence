#!/usr/bin/env python3
"""Emit an honest, machine-readable audit of NSE supply-chain evidence coverage."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def load_json(path):
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def audit(output_dir):
    out = Path(output_dir)
    graph = load_json(out / "business_dna_graph.json")
    data = load_json(out / "supply_chain_data.json")
    discovery = load_json(out / "supply_chain_discovery_summary.json")
    coverage = graph.get("coverage", {}) if isinstance(graph, dict) else {}
    relationships = data.get("relationships", []) if isinstance(data, dict) else []
    candidates = data.get("candidates", []) if isinstance(data, dict) else []
    evidence = data.get("evidence", []) if isinstance(data, dict) else []
    sources = data.get("sources", []) if isinstance(data, dict) else []

    scanned = int(discovery.get("companies_scanned", 0) or 0)
    cached = int(discovery.get("discovery_cache_symbols", 0) or 0)
    refreshed = int(discovery.get("companies_refreshed", 0) or 0)
    docs = int(discovery.get("documents_discovered", 0) or 0)
    verified_edges = int(coverage.get("verified_edges", len(relationships)) or 0)
    companies = int(coverage.get("listed_companies", 0) or 0)
    companies_with_edges = int(coverage.get("companies_with_verified_edges", 0) or 0)
    remaining_unseen = max(0, scanned - cached)

    blockers = []
    warnings = []
    if not graph or not data or not discovery:
        blockers.append("One or more required supply-chain datasets are missing or invalid.")
    if verified_edges == 0:
        blockers.append("No verified supplier/customer/buyer/distributor relationships are available.")
    if not candidates:
        warnings.append("No unverified named-counterparty candidates were extracted.")
    if remaining_unseen:
        warnings.append(f"{remaining_unseen} of {scanned} NSE issuers have not yet entered the discovery cache.")
    if discovery.get("time_budget_exhausted"):
        warnings.append("The discovery time budget was exhausted; this is a partial batch.")
    if docs == 0:
        warnings.append("No annual-report or BRSR documents were discovered.")

    result = {
        "schema_version": "1.0",
        "stage": "supply-chain-coverage-audit",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "BLOCKED" if blockers else ("PARTIAL" if warnings else "READY"),
        "publishable_as_complete": not blockers and not warnings,
        "blockers": blockers,
        "warnings": warnings,
        "coverage": {
            "nse_issuers_in_universe": scanned,
            "issuers_ever_cached": cached,
            "issuers_not_yet_cached": remaining_unseen,
            "issuers_refreshed_this_run": refreshed,
            "documents_discovered_this_run": docs,
            "registered_sources_in_output": len(sources),
            "evidence_pages_in_output": len(evidence),
            "unverified_named_candidates": len(candidates),
            "verified_relationships": verified_edges,
            "issuers_with_verified_relationships": companies_with_edges,
            "issuers_without_verified_relationships": max(0, companies - companies_with_edges),
            "verified_relationship_coverage_pct": round(100 * companies_with_edges / companies, 2) if companies else 0.0,
        },
        "policy": "Zero verified edges is a blocked completeness result, not proof that issuers have no counterparties. Never promote candidates or aggregate concentration metrics to verified named relationships.",
    }
    (out / "supply_chain_coverage_audit.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    audit(args.output_dir)
