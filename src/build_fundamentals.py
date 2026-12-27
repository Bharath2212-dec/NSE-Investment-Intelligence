#!/usr/bin/env python3
"""Calculate transparent company financial ratios from filing-linked reported facts.

Input facts are never fabricated. A ratio is emitted only when its required
reported inputs are present, compatible and non-zero. Market valuation ratios
remain unavailable until a point-in-time market price and share/capitalisation
data source is connected.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def safe_div(numerator, denominator):
    n, d = number(numerator), number(denominator)
    if n is None or d is None or d == 0:
        return None
    return n / d


def ratio(name, value, unit="%", formula="", inputs=None):
    return {
        "name": name,
        "company_value": round(value, 4) if value is not None else None,
        "unit": unit,
        "calculation_status": "calculated" if value is not None else "insufficient_reported_inputs",
        "formula": formula,
        "inputs": inputs or [],
    }


def calculate_company(facts):
    # Keep the latest filed observation for each metric/year. Preserve fiscal
    # year rather than assuming every issuer follows a calendar year.
    by_year = defaultdict(dict)
    metadata = {}
    for fact in facts:
        metric = str(fact.get("metric") or "")
        year = str(fact.get("fiscal_year") or fact.get("frame_year") or "")
        value = number(fact.get("value"))
        if not metric or not year or value is None:
            continue
        old = by_year[year].get(metric)
        if old is None or str(fact.get("filed_date") or "") >= str(old.get("filed_date") or ""):
            by_year[year][metric] = fact
        metadata[metric] = fact

    years = sorted(by_year, key=lambda x: (int(x) if x.isdigit() else -1))
    if not years:
        return None

    series = []
    for index, year in enumerate(years):
        current = by_year[year]
        previous = by_year[years[index - 1]] if index else {}
        def v(key, source=current):
            item = source.get(key)
            return number(item.get("value")) if item else None
        def avg(key):
            a, b = v(key), v(key, previous)
            return (a + b) / 2 if a is not None and b is not None else None

        revenue = v("revenue")
        gross_profit = v("gross_profit")
        operating_income = v("operating_income")
        net_income = v("net_income")
        assets = v("total_assets")
        equity = v("shareholders_equity")
        current_assets = v("current_assets")
        current_liabilities = v("current_liabilities")
        cash = v("cash_and_equivalents")
        inventory = v("inventory")
        short_debt = v("short_term_debt")
        long_debt = v("long_term_debt")
        debt = (short_debt or 0) + (long_debt or 0) if short_debt is not None or long_debt is not None else None
        ocf = v("operating_cash_flow")
        capex = v("capital_expenditure")
        interest = v("interest_expense")
        fcf = ocf - abs(capex) if ocf is not None and capex is not None else None
        capital_employed = (avg("total_assets") - avg("current_liabilities")
                            if avg("total_assets") is not None and avg("current_liabilities") is not None else None)

        ratios = [
            ratio("GROSS MARGIN", safe_div(gross_profit, revenue) * 100 if safe_div(gross_profit, revenue) is not None else None,
                  formula="Gross profit / revenue × 100", inputs=["gross_profit", "revenue"]),
            ratio("OPERATING MARGIN", safe_div(operating_income, revenue) * 100 if safe_div(operating_income, revenue) is not None else None,
                  formula="Operating income / revenue × 100", inputs=["operating_income", "revenue"]),
            ratio("NET MARGIN", safe_div(net_income, revenue) * 100 if safe_div(net_income, revenue) is not None else None,
                  formula="Net income / revenue × 100", inputs=["net_income", "revenue"]),
            ratio("ROA", safe_div(net_income, avg("total_assets")) * 100 if safe_div(net_income, avg("total_assets")) is not None else None,
                  formula="Net income / average total assets × 100", inputs=["net_income", "total_assets (current and prior year)"]),
            ratio("ROE", safe_div(net_income, avg("shareholders_equity")) * 100 if safe_div(net_income, avg("shareholders_equity")) is not None else None,
                  formula="Net income / average shareholders' equity × 100", inputs=["net_income", "shareholders_equity (current and prior year)"]),
            ratio("ROCE", safe_div(operating_income, capital_employed) * 100 if safe_div(operating_income, capital_employed) is not None else None,
                  formula="Operating income / average (assets − current liabilities) × 100",
                  inputs=["operating_income", "total_assets", "current_liabilities (current and prior year)"]),
            ratio("CURRENT RATIO", safe_div(current_assets, current_liabilities),
                  unit="x", formula="Current assets / current liabilities", inputs=["current_assets", "current_liabilities"]),
            ratio("QUICK RATIO", safe_div((current_assets - inventory) if current_assets is not None and inventory is not None else None, current_liabilities),
                  unit="x", formula="(Current assets − inventory) / current liabilities", inputs=["current_assets", "inventory", "current_liabilities"]),
            ratio("DEBT / EQUITY", safe_div(debt, equity),
                  unit="x", formula="Reported short-term and long-term debt / shareholders' equity",
                  inputs=["short_term_debt", "long_term_debt", "shareholders_equity"]),
            ratio("NET DEBT", (debt - cash) if debt is not None and cash is not None else None,
                  unit="reported currency", formula="Reported debt − cash and equivalents", inputs=["short_term_debt", "long_term_debt", "cash_and_equivalents"]),
            ratio("INTEREST COVERAGE", safe_div(operating_income, abs(interest)) if operating_income is not None and interest is not None else None,
                  unit="x", formula="Operating income / absolute interest expense", inputs=["operating_income", "interest_expense"]),
            ratio("ASSET TURNOVER", safe_div(revenue, avg("total_assets")),
                  unit="x", formula="Revenue / average total assets", inputs=["revenue", "total_assets (current and prior year)"]),
            ratio("FREE CASH FLOW", fcf, unit="reported currency", formula="Operating cash flow − capital expenditure", inputs=["operating_cash_flow", "capital_expenditure"]),
            ratio("FCF MARGIN", safe_div(fcf, revenue) * 100 if safe_div(fcf, revenue) is not None else None,
                  formula="Free cash flow / revenue × 100", inputs=["operating_cash_flow", "capital_expenditure", "revenue"]),
            # Price-dependent ratios are deliberately explicit and unavailable
            # until market cap / share count / market price is sourced.
            ratio("P/E", None, unit="x", formula="Market price per share / diluted EPS; market price and diluted EPS required",
                  inputs=["point-in-time market price", "diluted EPS"]),
            ratio("EV/EBITDA", None, unit="x", formula="Enterprise value / EBITDA; market cap, debt, cash and D&A required",
                  inputs=["market capitalisation", "debt", "cash_and_equivalents", "EBITDA"]),
            ratio("P/B", None, unit="x", formula="Market capitalisation / shareholders' equity",
                  inputs=["market capitalisation", "shareholders_equity"]),
            ratio("P/S", None, unit="x", formula="Market capitalisation / revenue",
                  inputs=["market capitalisation", "revenue"]),
        ]
        unit = next((str(f.get("unit")) for f in current.values() if f.get("unit")), "reported currency")
        filing = next((f for f in current.values() if f.get("filing_url")), {})
        reported = {k: v(k) for k in sorted(current)}
        series.append({
            "fiscal_year": year,
            "currency": unit,
            "reported": reported,
            "ratios": ratios,
            "filed_date": max((str(f.get("filed_date") or "") for f in current.values()), default=""),
            "source": filing.get("source") or "Filing-linked reported facts",
            "source_url": filing.get("filing_url") or "",
        })

    latest = series[-1]
    return {
        "status": "calculated" if any(r["company_value"] is not None for r in latest["ratios"]) else "insufficient_data",
        "fiscal_year": latest["fiscal_year"],
        "currency": latest["currency"],
        "profile": {"data": {}},
        "key_ratios": {"data": latest["ratios"]},
        "annual_history": series,
        "reported_facts": latest["reported"],
        "source": latest["source"],
        "source_url": latest["source_url"],
        "filed_date": latest["filed_date"],
        "methodology": "Ratios calculated from reported annual facts. Ratios requiring unavailable inputs remain null; no values are estimated.",
    }



def annual_dataset_company(company):
    """Convert extracted annual-report statements into the terminal fundamentals schema."""
    bases = company.get("bases", {}) if isinstance(company, dict) else {}
    preferred = "consolidated" if "consolidated" in bases else "standalone"
    if not any(r.get("use_for_ratios") for r in bases.get(preferred, {}).get("records", [])):
        alternate = "standalone" if preferred == "consolidated" else "consolidated"
        if any(r.get("use_for_ratios") for r in bases.get(alternate, {}).get("records", [])):
            preferred = alternate
    history_by_basis = {}
    for basis, data in bases.items():
        history, previous, previous_year = [], None, None
        for record in (data.get("records", []) if isinstance(data, dict) else []):
            reported = record.get("reported", {}) or {}
            revenue = number(reported.get("revenue"))
            profit = number(reported.get("profit"))
            assets = number(reported.get("assets"))
            equity = number(reported.get("equity"))
            safe = record.get("use_for_ratios") is True
            year = int(record.get("fiscal_year_end") or 0)
            def pct(n, d):
                value = safe_div(n, d)
                return value * 100 if value is not None else None
            consecutive = previous_year is not None and year == previous_year + 1
            ratios = [
                ratio("NET MARGIN", pct(profit, revenue),
                      formula="Net profit / revenue × 100", inputs=["profit", "revenue"]),
                ratio("ROA", pct(profit, assets),
                      formula="Net profit / year-end total assets × 100 (source dataset methodology)",
                      inputs=["profit", "assets"]),
                ratio("ROE", pct(profit, equity),
                      formula="Net profit / year-end total equity × 100 (source dataset methodology)",
                      inputs=["profit", "equity"]),
                ratio("EQUITY / ASSETS", pct(equity, assets),
                      formula="Year-end total equity / total assets × 100", inputs=["equity", "assets"]),
                ratio("REVENUE GROWTH",
                      pct(revenue - number(previous.get("revenue")), number(previous.get("revenue")))
                      if safe and revenue is not None and consecutive and previous
                      and number(previous.get("revenue")) not in (None, 0) else None,
                      formula="Revenue change / immediately prior-year revenue × 100",
                      inputs=["revenue (current and immediately prior year)"]),
            ]
            if not safe:
                ratios = [ratio(x["name"], None, unit=x["unit"], formula=x["formula"], inputs=x["inputs"])
                          for x in ratios]
            history.append({
                "fiscal_year": str(year), "fiscal_year_label": record.get("fiscal_year"),
                "basis": basis, "currency": "INR",
                "unit": record.get("reported_unit", "INR crore except EPS as printed"),
                "reported": reported, "ratios": ratios,
                "quality": record.get("quality", "UNKNOWN"), "filed_date": "",
                "source": company.get("source"), "source_url": company.get("source_url"),
                "original_pdf_url": None,
            })
            if safe:
                previous, previous_year = reported, year
        history_by_basis[basis] = history
    chosen = history_by_basis.get(preferred, [])
    valid = [x for x in chosen if x.get("quality") == "UNFLAGGED"]
    latest = valid[-1] if valid else None
    if latest is None:
        return None
    reported = latest.get("reported", {})
    return {
        "symbol": company.get("symbol"), "company_name": company.get("company_name"),\n        "status": "calculated", "fiscal_year": latest.get("fiscal_year"), "currency": "INR",
        "profile": {"data": {"company_name": company.get("company_name"),
                             "sector": company.get("sector"), "industry": company.get("industry")}},
        "key_ratios": {"data": latest.get("ratios", [])},
        "annual_history": chosen, "annual_history_by_basis": history_by_basis,
        "reported_facts": {
            "revenue": number(reported.get("revenue")),
            "net_income": number(reported.get("profit")),
            "profit_before_tax": number(reported.get("pbt")),
            "total_assets": number(reported.get("assets")),
            "shareholders_equity": number(reported.get("equity")),
            "operating_cash_flow": number(reported.get("cfo")),
            "eps": number(reported.get("eps")),
        },
        "source": company.get("source"), "source_url": company.get("source_url"), "filed_date": "",
        "dataset_license": company.get("dataset_license"),
        "dataset_license_url": company.get("license_url"),
        "dataset_methodology_url": company.get("methodology_url"),
        "data_quality": "EXTRACTED_DATASET_UNVERIFIED_AGAINST_PDF_IN_THIS_PIPELINE",
        "selected_statement_basis": preferred,
        "latest_unflagged_fiscal_year": latest.get("fiscal_year"),
        "latest_source_record_quality": latest.get("quality"),
        "methodology": "Annual-report values are INR crore except EPS as printed. Flagged scale-outlier years are excluded from ratios. ROA/ROE use year-end balances. Market multiples remain null without aligned market inputs.",
    }


def build(input_path="output/global_financials.json", output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    source = Path(input_path)
    facts = json.loads(source.read_text(encoding="utf-8")) if source.exists() else []
    grouped = defaultdict(list)
    for fact in facts:
        ticker = str(fact.get("ticker") or "").strip().upper()
        key = ticker or str(fact.get("cik") or "").strip()
        if key:
            grouped[key].append(fact)
    companies = {}
    for key, rows in grouped.items():
        calculated = calculate_company(rows)
        if calculated:
            companies[key] = calculated
    annual_path = out / "annual_report_financials.json"
    annual_payload = json.loads(annual_path.read_text(encoding="utf-8")) if annual_path.exists() else {}
    annual_companies = annual_payload.get("companies", {}) if isinstance(annual_payload, dict) else {}
    annual_imported = 0
    for symbol, company in annual_companies.items():
        converted = annual_dataset_company(company)
        if converted:
            if symbol in companies:
                converted["sec_data"] = companies[symbol]
            companies[symbol] = converted
            annual_imported += 1
    status = {
        "status": "available" if companies else "unavailable",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_facts": len(facts),
        "companies": len(companies),
        "annual_report_dataset_companies": annual_imported,
        "annual_report_dataset_commit": annual_payload.get("source_commit") if isinstance(annual_payload, dict) else None,
        "ratios_calculated": ["GROSS MARGIN", "OPERATING MARGIN", "NET MARGIN", "ROA", "ROE", "ROCE",
                              "CURRENT RATIO", "QUICK RATIO", "DEBT / EQUITY", "NET DEBT",
                              "INTEREST COVERAGE", "ASSET TURNOVER", "FREE CASH FLOW", "FCF MARGIN"],
        "valuation_ratios_waiting_for_market_inputs": ["P/E", "EV/EBITDA", "P/B", "P/S"],
        "coverage_note": "Indian NSE issuers use the attributed CC BY 4.0 annual-report extraction dataset where matched; SEC facts remain a separate source. Annual-report dataset values have no original PDF page citations in this import and must be checked against issuer reports. Flagged years are excluded from ratios; valuation multiples remain null until aligned market inputs exist.",
    }
    payload = {"status": status["status"], "generated_at_utc": status["generated_at_utc"],
               "coverage": status, "companies": companies}
    (out / "fundamentals_data.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    (out / "fundamentals_calculation_status.json").write_text(
        json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FUNDAMENTALS CALCULATOR: {len(companies)} companies; {annual_imported} from annual-report dataset; {len(facts)} SEC filing-linked facts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/global_financials.json")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.input, args.output_dir)
