#!/usr/bin/env python3
"""Publish explicit deployment/connector readiness for pending investment modules."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def load_json(path: Path, default: Any = None) -> Any:
    if not path.is_file() or path.stat().st_size == 0:
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def count_rows(value: Any, keys: tuple[str, ...]) -> int:
    if isinstance(value, list):
        return len(value)
    if isinstance(value, dict):
        for key in keys:
            item = value.get(key)
            if isinstance(item, (list, dict)):
                return len(item)
    return 0


def build(output_dir: str = "output") -> dict[str, Any]:
    out = Path(output_dir)
    catalogue = load_json(out / "investment_catalogue.json", {}) or {}
    coverage = load_json(out / "company_data_coverage.json", {}) or {}
    fundamentals = load_json(out / "fundamentals_data.json", {}) or {}
    facts_status = load_json(out / "global_financials_status.json", {}) or {}
    directory_status = load_json(out / "global_directory_status.json", {}) or {}
    nse_xbrl_status = load_json(out / "nse_financials_status.json", {}) or {}
    annual_report_status = load_json(out / "annual_report_financials_status.json", {}) or {}
    annual_report_docs = load_json(out / "annual_report_documents.json", {}) or {}
    graph = load_json(out / "business_dna_graph.json", {}) or {}
    supply = load_json(out / "supply_chain_data.json", {}) or {}

    companies = fundamentals.get("companies", {}) if isinstance(fundamentals, dict) else {}
    sec_company_count = len(companies) if isinstance(companies, dict) else 0
    sec_facts_count = int(facts_status.get("records") or 0)
    graph_nodes = graph.get("nodes", []) if isinstance(graph, dict) else []
    graph_edges = graph.get("edges", []) if isinstance(graph, dict) else []
    candidates = graph.get("unverified_candidates", []) if isinstance(graph, dict) else []
    issuer_count = len(graph_nodes) if isinstance(graph_nodes, list) else 0
    verified_edges = len(graph_edges) if isinstance(graph_edges, list) else 0
    candidate_count = len(candidates) if isinstance(candidates, list) else 0
    coverage_companies = coverage.get("companies", []) if isinstance(coverage, dict) else []
    coverage_count = len(coverage_companies) if isinstance(coverage_companies, list) else 0

    # Count NSE financial facts from the NSE coverage catalogue, not from SEC
    # registrants whose tickers may happen to match an Indian listed symbol.
    nse_companies_with_facts = 0
    nse_fact_records = 0
    nse_multiples_populated = 0
    classification_count = 0
    if isinstance(coverage_companies, list):
        for row in coverage_companies:
            if not isinstance(row, dict):
                continue
            facts = row.get("financial_facts", {})
            if isinstance(facts, dict):
                available = sum(1 for item in facts.values() if isinstance(item, dict)
                                and item.get("status") == "AVAILABLE" and item.get("value") is not None)
                nse_fact_records += available
                if available:
                    nse_companies_with_facts += 1
            multiples = row.get("valuation", {})
            if isinstance(multiples, dict):
                nse_multiples_populated += sum(1 for item in multiples.values()
                    if isinstance(item, dict) and item.get("value") is not None)
            if row.get("classification_verified") is True and row.get("sector") and row.get("industry"):
                classification_count += 1

    sources = catalogue.get("sources", {}) if isinstance(catalogue, dict) else {}
    nse_filings = sources.get("nse_filings", {}) if isinstance(sources, dict) else {}
    amfi = sources.get("amfi", {}) if isinstance(sources, dict) else {}
    nse_filing_records = int(nse_filings.get("records") or 0) if isinstance(nse_filings, dict) else 0
    amfi_records = int(amfi.get("records") or 0) if isinstance(amfi, dict) else 0

    nse_status = str(nse_filings.get("status") or "UNAVAILABLE").upper() if isinstance(nse_filings, dict) else "UNAVAILABLE"
    nse_xbrl_state = str(nse_xbrl_status.get("status") or "NOT_RUN").upper()
    nse_xbrl_fact_count = int(nse_xbrl_status.get("numeric_xbrl_facts") or 0)
    annual_report_companies = int(annual_report_status.get("companies_imported") or 0)
    annual_report_records = int(annual_report_status.get("company_year_basis_records") or 0)
    annual_report_document_count = count_rows(annual_report_docs, ("documents",))
    nse_xbrl_issuer_count = int(nse_xbrl_status.get("issuers_with_facts") or 0)
    sec_directory = str(directory_status.get("status") or "unavailable").upper()
    sec_financials = str(facts_status.get("status") or "unavailable").upper()

    report = {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "release_mode": "FEATURE_SHELLS_DEPLOYED_CONNECTORS_CAN_BE_ADDED_LATER",
        "principles": [
            "Missing data is null/unavailable, never converted to zero.",
            "SEC data covers SEC reporting issuers and is not a substitute for NSE company filings.",
            "No Angel One credentials, broker sessions or trading endpoints are exposed in the public site.",
            "Peer medians require verified matching sector, industry and comparable fiscal period.",
            "DCF calculations require explicit user/verified cash-flow and discount-rate inputs."
        ],
        "modules": [
            {
                "id": "nse_fundamentals",
                "name": "NSE company financial statements",
                "status": "ANNUAL_REPORT_DATASET_AVAILABLE" if annual_report_companies else ("RAW_XBRL_CONNECTED" if nse_xbrl_fact_count else ("PERMISSION_REQUIRED" if nse_xbrl_state == "PERMISSION_REQUIRED" else "SOURCE_BLOCKED" if nse_xbrl_state == "SOURCE_UNAVAILABLE" else "PARTIAL_DATA_PENDING_FIRST_BATCH")),
                "detail": "NSE terms prohibit systematic automated collection without express written permission. The connector is implemented but stays disabled until the repository secret NSE_DATA_PERMISSION is set to approved after permission is obtained. Standardised metric mapping follows ingestion.",
                "metrics": {"annual_report_dataset_companies": annual_report_companies, "annual_report_company_year_basis_records": annual_report_records, "companies_with_standardised_facts": nse_companies_with_facts, "standardised_fact_records": nse_fact_records,
                            "raw_xbrl_issuers_with_facts": nse_xbrl_issuer_count, "raw_xbrl_numeric_facts": nse_xbrl_fact_count,
                            "nse_issuer_universe": coverage_count},
                "next_step": "Use the attributed annual-report dataset now; expand missing issuers through issuer-hosted reports and obtain exchange permission before enabling NSE automated XBRL retrieval."
            },
            {
                "id": "annual_report_documents",
                "name": "Original issuer annual-report PDFs",
                "status": "DOCUMENTS_DISCOVERED" if annual_report_document_count else "DISCOVERY_IN_PROGRESS",
                "detail": "The issuer-report discovery queue scans the full NSE cash-equity universe in batches. Each discovered document retains issuer symbol, title, URL and retrieval status; extracted relationship candidates retain page-level evidence. A missing document is not evidence that no report exists.",
                "metrics": {"annual_report_documents": annual_report_document_count,
                            "companies_scanned": int((load_json(out / "supply_chain_discovery_summary.json", {}) or {}).get("companies_scanned") or 0),
                            "companies_refreshed": int((load_json(out / "supply_chain_discovery_summary.json", {}) or {}).get("companies_refreshed") or 0)},
                "next_step": "Continue the rolling discovery queue and verify original report links and statement pages before promoting extracted values."
            },
            {
                "id": "sec_data",
                "name": "SEC issuer / XBRL connector",
                "status": "CONFIGURATION_REQUIRED" if "CONFIGURATION_REQUIRED" in {sec_directory, sec_financials} else
                          "CONNECTED" if sec_facts_count > 0 else "SOURCE_UNAVAILABLE",
                "detail": "SEC XBRL is a separate source for SEC reporting issuers; it does not cover the full Indian listed-company universe.",
                "metrics": {"issuer_directory_status": sec_directory, "financials_status": sec_financials,
                            "financial_fact_records": sec_facts_count, "sec_companies_with_facts": sec_company_count},
                "next_step": "Configure a valid SEC_CONTACT repository secret and confirm access; use NSE/company disclosures for Indian filings."
            },
            {
                "id": "valuation",
                "name": "P/E, P/B, P/S and EV/EBITDA",
                "status": "INPUTS_PENDING" if nse_multiples_populated == 0 else "PARTIAL_DATA",
                "detail": "Calculation functions are deployed. Multiples remain blank until price, EPS, book value, sales and EV/EBITDA inputs are verified and date-aligned.",
                "metrics": {"populated_multiples": nse_multiples_populated, "companies_with_reported_facts": nse_companies_with_facts},
                "next_step": "Connect reported statements, point-in-time prices, shares and enterprise-value components."
            },
            {
                "id": "peer_benchmarks",
                "name": "Verified peer benchmarks",
                "status": "CLASSIFICATION_PENDING" if classification_count == 0 else "INPUTS_PENDING",
                "detail": "Peer-median engine is deployed. It suppresses medians unless the comparison set has verified sector/industry, same fiscal period and a sufficient peer sample.",
                "metrics": {"companies_with_verified_classification": classification_count,
                            "minimum_comparable_peers": 3},
                "next_step": "Connect a sourced company-to-sector/industry classification map and comparable financial periods."
            },
            {
                "id": "dcf",
                "name": "DCF intrinsic value",
                "status": "CALCULATOR_READY_INPUTS_PENDING",
                "detail": "DCF calculator is deployed. It requires explicit free cash flow, annual growth assumptions, WACC, terminal growth, net debt and shares outstanding.",
                "metrics": {"calculation_engine": "READY", "populated_company_models": 0},
                "next_step": "Connect filing-backed cash flows and an auditable assumptions interface."
            },
            {
                "id": "business_dna",
                "name": "Business DNA / supplier and customer links",
                "status": "DIRECTORY_READY_RELATIONSHIPS_PENDING" if verified_edges == 0 else "PARTIAL_RELATIONSHIP_COVERAGE",
                "detail": "The NSE issuer directory is deployed. Relationship nodes appear only after a named counterparty is supported by a reviewed document URL, page and evidence excerpt.",
                "metrics": {"issuer_nodes": issuer_count, "verified_relationships": verified_edges,
                            "unverified_candidates": candidate_count,
                            "registered_sources": count_rows(supply, ("sources",)),
                            "evidence_pages": count_rows(supply, ("evidence_pages",))},
                "next_step": "Connect report discovery, extraction, review and page-level evidence persistence."
            },
            {
                "id": "live_market",
                "name": "Angel One live market feed",
                "status": "SCAFFOLD_PENDING_CREDENTIALS_AND_HOST",
                "detail": "Read-only service architecture is planned separately. It is not deployed or connected to this public Pages site; current stock datasets remain end-of-day.",
                "metrics": {"live_connection": False, "order_execution": False},
                "next_step": "Later configure private broker secrets and an always-on backend; never expose credentials in GitHub Pages."
            },
            {
                "id": "openbb_mcp",
                "name": "OpenBB / MCP NSE NEXUS connector",
                "status": "LOCAL_READ_ONLY_CONNECTOR_READY",
                "detail": "A free OpenBB V5 router extension exposes the published NSE NEXUS futures, options OI, market universe and company research payloads through REST and MCP. The API/MCP process runs locally or on infrastructure the owner controls; GitHub Pages remains the public data source.",
                "metrics": {"rest_routes": 6, "mcp_compatible": True, "futures_endpoint": True,
                            "paid_credentials_required": False, "live_quotes": False, "order_execution": False},
                "next_step": "Install the openbb_nse_extension package on the user's Windows/Linux machine and start openbb-api plus openbb-mcp; setup steps are in openbb_nse_extension/README.md."
            },
            {
                "id": "nse_filings",
                "name": "NSE corporate filings feed",
                "status": nse_status,
                "detail": "Exchange filing discovery status is reported independently from audited financial-statement extraction.",
                "metrics": {"records": nse_filing_records},
                "next_step": "Connect an accessible official filings source and retain document-level provenance."
            },
            {
                "id": "bse_filings",
                "name": "BSE corporate financial results",
                "status": "PERMISSION_REQUIRED_AND_MAPPING_REQUIRED",
                "detail": "BSE publishes financial results and integrated XBRL filings, but its website data is subject to access and redistribution restrictions. No automated collection is enabled without express permission and verified BSE scrip-code-to-ISIN mapping.",
                "metrics": {"official_results_page": "https://www.bseindia.com/corporates/Comp_Resultsnew.aspx", "automated_records": 0},
                "next_step": "Obtain written BSE data permission or a suitable licence, then connect a verified BSE scrip master mapping and filing adapter."
            },
            {
                "id": "amfi",
                "name": "Mutual-fund NAV catalogue",
                "status": str(amfi.get("status") or "UNAVAILABLE").upper() if isinstance(amfi, dict) else "UNAVAILABLE",
                "detail": "AMFI NAV is a scheme NAV observation, not a calculated return or live executable quote.",
                "metrics": {"schemes": amfi_records},
                "next_step": "Continue scheduled NAV refresh and add return history only from dated NAV observations."
            }
        ],
        "coverage": {"company_directory_entries": coverage_count,
                     "business_dna_issuer_nodes": issuer_count,
                     "business_dna_verified_relationships": verified_edges}
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "integration_status.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    print("INTEGRATION STATUS:", len(report["modules"]), "modules;",
          verified_edges, "verified Business DNA relationships")
    for item in report["modules"]:
        print(item["status"], item["id"], item["name"])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.output_dir)
