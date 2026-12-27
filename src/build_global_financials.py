#!/usr/bin/env python3
"""Build a filing-linked annual financial facts database from SEC XBRL Frames.

The SEC Frames API aggregates standardized disclosures across reporting issuers.
This first global financial layer covers SEC-listed/registered issuers only; it
does not claim worldwide company coverage. Missing facts remain missing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = "https://data.sec.gov/api/xbrl/frames"
SEC_ARCHIVE = "https://www.sec.gov/Archives/edgar/data"
CONTACT = os.environ.get("SEC_CONTACT", "").strip()
CONTACT_VALID = bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", CONTACT))
HEADERS = {
    "User-Agent": f"NSE Investment Intelligence research contact {CONTACT}",
    "Accept": "application/json",
}

# Metric tags are ordered by preferred standard concept. Each frame is fetched
# across all companies for a year, avoiding thousands of per-company requests.
METRICS = {
    "revenue": {"period": "duration", "concepts": [
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "Revenues"), ("us-gaap", "SalesRevenueNet"), ("ifrs-full", "Revenue")]},
    "gross_profit": {"period": "duration", "concepts": [
        ("us-gaap", "GrossProfit"), ("ifrs-full", "GrossProfit")]},
    "operating_income": {"period": "duration", "concepts": [
        ("us-gaap", "OperatingIncomeLoss"), ("ifrs-full", "OperatingProfitLoss")]},
    "net_income": {"period": "duration", "concepts": [
        ("us-gaap", "NetIncomeLoss"), ("ifrs-full", "ProfitLoss")]},
    "total_assets": {"period": "instant", "concepts": [
        ("us-gaap", "Assets"), ("ifrs-full", "Assets")]},
    "total_liabilities": {"period": "instant", "concepts": [
        ("us-gaap", "Liabilities"), ("ifrs-full", "Liabilities")]},
    "shareholders_equity": {"period": "instant", "concepts": [
        ("us-gaap", "StockholdersEquity"),
        ("us-gaap", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"),
        ("ifrs-full", "Equity")]},
    "current_assets": {"period": "instant", "concepts": [
        ("us-gaap", "AssetsCurrent"), ("ifrs-full", "CurrentAssets")]},
    "current_liabilities": {"period": "instant", "concepts": [
        ("us-gaap", "LiabilitiesCurrent"), ("ifrs-full", "CurrentLiabilities")]},
    "short_term_debt": {"period": "instant", "concepts": [
        ("us-gaap", "ShortTermBorrowings"), ("us-gaap", "ShortTermDebtCurrent"),
        ("ifrs-full", "CurrentBorrowings")]},
    "long_term_debt": {"period": "instant", "concepts": [
        ("us-gaap", "LongTermDebtNoncurrent"), ("us-gaap", "LongTermDebt"),
        ("ifrs-full", "NoncurrentBorrowings")]},
    "cash_and_equivalents": {"period": "instant", "concepts": [
        ("us-gaap", "CashAndCashEquivalentsAtCarryingValue"),
        ("ifrs-full", "CashAndCashEquivalents")]},
    "inventory": {"period": "instant", "concepts": [
        ("us-gaap", "InventoryNet"), ("ifrs-full", "Inventories")]},
    "interest_expense": {"period": "duration", "concepts": [
        ("us-gaap", "InterestExpenseNonOperating"),
        ("us-gaap", "InterestAndDebtExpense"), ("ifrs-full", "FinanceCosts")]},
    "depreciation_amortization": {"period": "duration", "concepts": [
        ("us-gaap", "DepreciationDepletionAndAmortization"),
        ("us-gaap", "DepreciationDepletionAndAmortizationPropertyPlantAndEquipment"),
        ("ifrs-full", "DepreciationDepletionAndAmortisationExpense")]},
    "operating_cash_flow": {"period": "duration", "concepts": [
        ("us-gaap", "NetCashProvidedByUsedInOperatingActivities"),
        ("ifrs-full", "CashFlowsFromUsedInOperatingActivities")]},
    "capital_expenditure": {"period": "duration", "concepts": [
        ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment"),
        ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities")]},
}
ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A"}


def session():
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers.update(HEADERS)
    return s


def load_issuers(path: Path) -> dict[str, dict]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    frame = pd.read_csv(path, dtype={"cik": str})
    result = {}
    for row in frame.to_dict("records"):
        cik = str(row.get("cik", "")).split(".")[0].zfill(10)
        if cik.strip("0"):
            result[cik] = row
    return result


def fetch_frame(client, taxonomy, concept, period):
    url = f"{BASE}/{taxonomy}/{concept}/USD/{period}.json"
    response = client.get(url, timeout=60)
    if response.status_code == 404:
        return [], url
    response.raise_for_status()
    payload = response.json()
    return payload.get("data", []), url


def build(output_dir="output", years=3):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    issuers = load_issuers(out / "global_companies.csv")
    checked = datetime.now(timezone.utc).isoformat()
    current_year = datetime.now(timezone.utc).year
    target_years = list(range(current_year - 1, current_year - max(1, years) - 1, -1))
    client = session()
    records, source_errors, successful_frames = [], [], 0

    if not issuers or not CONTACT_VALID:
        # Never send SEC requests with a missing or placeholder contact identity.
        # Publish schema-correct empty datasets in a clearly degraded state.
        columns = [
            "cik", "company_name", "ticker", "exchange", "metric", "value", "unit",
            "frame_year", "fiscal_year", "fiscal_period", "period_start", "period_end",
            "filed_date", "form", "taxonomy", "concept", "accession", "filing_url",
            "source_api_url", "source"
        ]
        pd.DataFrame(columns=columns).to_csv(out / "global_financials.csv", index=False)
        (out / "global_financials.json").write_text("[]", encoding="utf-8")
        status = {
            "status": "configuration_required" if not CONTACT_VALID else "unavailable", "source": "US SEC XBRL Frames API",
            "generated_utc": checked, "records": 0, "companies_with_facts": 0,
            "issuers_in_scope": len(issuers), "years_requested": target_years,
            "metrics": list(METRICS), "successful_frame_requests": 0,
            "source_errors": ([] if CONTACT_VALID else ["SEC_CONTACT is missing or is not a valid contact email; configure the GitHub Actions secret SEC_CONTACT."]),
            "coverage_note": "SEC issuer directory unavailable or SEC contact configuration is missing; no financial facts were generated. Empty datasets are intentional and must not be interpreted as zero financial values.",
        }
    else:
        for metric, spec in METRICS.items():
            found_for_metric = set()
            for year in target_years:
                period = f"CY{year}" + ("I" if spec["period"] == "instant" else "")
                frame_rows = []
                used_url = None
                for taxonomy, concept in spec["concepts"]:
                    try:
                        candidate, url = fetch_frame(client, taxonomy, concept, period)
                        time.sleep(0.12)
                        # A fallback concept is used only if the preferred tag
                        # produced no issuer facts for this calendar frame.
                        candidate = [x for x in candidate
                                     if str(x.get("cik", "")).zfill(10) in issuers
                                     and x.get("form") in ANNUAL_FORMS
                                     and str(x.get("val", "")).strip() != ""]
                        if candidate:
                            frame_rows, used_url = candidate, url
                            successful_frames += 1
                            break
                    except (requests.RequestException, ValueError, KeyError) as exc:
                        source_errors.append(f"{taxonomy}/{concept}/{period}: {type(exc).__name__}: {exc}")
                # Keep the most recently filed annual fact per issuer and frame.
                selected = {}
                for fact in frame_rows:
                    cik = str(fact.get("cik", "")).zfill(10)
                    previous = selected.get(cik)
                    if previous is None or str(fact.get("filed", "")) > str(previous.get("filed", "")):
                        selected[cik] = fact
                for cik, fact in selected.items():
                    issuer = issuers[cik]
                    accession = str(fact.get("accn", ""))
                    accession_path = accession.replace("-", "")
                    filing_url = (f"{SEC_ARCHIVE}/{int(cik)}/{accession_path}/{accession}-index.htm"
                                  if accession and cik.strip("0") else "")
                    records.append({
                        "cik": cik,
                        "company_name": str(issuer.get("company_name") or fact.get("entityName") or ""),
                        "ticker": str(issuer.get("ticker") or ""),
                        "exchange": str(issuer.get("exchange") or ""),
                        "metric": metric,
                        "value": fact.get("val"),
                        "unit": "USD",
                        "frame_year": year,
                        "fiscal_year": fact.get("fy"),
                        "fiscal_period": fact.get("fp"),
                        "period_start": fact.get("start", ""),
                        "period_end": fact.get("end", ""),
                        "filed_date": fact.get("filed", ""),
                        "form": fact.get("form", ""),
                        "taxonomy": used_url.split("/")[-4] if used_url else "",
                        "concept": used_url.split("/")[-3] if used_url else "",
                        "accession": accession,
                        "filing_url": filing_url,
                        "source_api_url": used_url or "",
                        "source": "US SEC XBRL Frames API",
                    })
                    found_for_metric.add(cik)
            print(f"FINANCIAL METRIC {metric}: {len(found_for_metric)} issuers")

        if records:
            frame = pd.DataFrame(records)
            frame = frame.sort_values(["cik", "metric", "frame_year", "filed_date"])
            frame = frame.drop_duplicates(["cik", "metric", "frame_year"], keep="last")
            frame = frame.sort_values(["company_name", "metric", "frame_year"])
            frame.to_csv(out / "global_financials.csv", index=False)
            payload_rows = frame.astype(object).where(pd.notna(frame), None).to_dict("records")
            (out / "global_financials.json").write_text(
                json.dumps(payload_rows, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                encoding="utf-8"
            )
        else:
            pd.DataFrame(columns=[
                "cik", "company_name", "ticker", "exchange", "metric", "value", "unit",
                "frame_year", "fiscal_year", "fiscal_period", "period_start", "period_end",
                "filed_date", "form", "taxonomy", "concept", "accession", "filing_url",
                "source_api_url", "source"
            ]).to_csv(out / "global_financials.csv", index=False)
            (out / "global_financials.json").write_text("[]", encoding="utf-8")

        status = {
            "status": "available" if records else "unavailable",
            "source": "US SEC XBRL Frames API",
            "source_url": "https://www.sec.gov/search-filings/edgar-application-programming-interfaces",
            "generated_utc": checked,
            "records": len(records),
            "companies_with_facts": len({r["cik"] for r in records}),
            "issuers_in_scope": len(issuers),
            "years_requested": target_years,
            "metrics": list(METRICS),
            "successful_frame_requests": successful_frames,
            "source_errors": source_errors[:20],
            "coverage_note": (
                "Annual USD facts reported in SEC annual filings by issuers present in the SEC exchange directory. "
                "Calendar-year frames can differ from issuer fiscal years. Only facts actually disclosed are shown. "
                "This is not a complete worldwide company or financial-statement database."
            ),
            "methodology": "SEC XBRL Frames API; preferred standard taxonomy concepts with documented fallbacks; latest annual filing per issuer, metric and frame year.",
        }
    (out / "global_financials_status.json").write_text(
        json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("GLOBAL FINANCIAL DATABASE:", status["records"], "facts;",
          status.get("companies_with_facts", 0), "companies")
    print("STATUS:", status["status"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--years", type=int, default=3)
    args = parser.parse_args()
    build(args.output_dir, args.years)
