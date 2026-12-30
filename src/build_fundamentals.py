#!/usr/bin/env python3
"""Calculate transparent company ratios from NSE annual-report statements.

Reported values are imported from the attributed NSE issuer dataset. Ratios
are calculated only when the required reported inputs are available and pass
the source quality checks. Market valuation ratios remain unavailable until
point-in-time NSE market prices and aligned share/capitalisation inputs exist.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def first_number(mapping, *keys):
    """Return the first finite reported value; never replace missing facts with zero."""
    for key in keys:
        value = number(mapping.get(key)) if isinstance(mapping, dict) else None
        if value is not None:
            return value
    return None


def safe_div(numerator, denominator):
    n, d = number(numerator), number(denominator)
    if n is None or d is None or d == 0:
        return None
    return n / d


def cagr_percent(current, prior, years):
    """CAGR only for positive, comparable endpoint values."""
    current, prior = number(current), number(prior)
    if years <= 0 or current is None or prior is None or current <= 0 or prior <= 0:
        return None
    return ((current / prior) ** (1 / years) - 1) * 100


def calculate_market_multiples(price, face_value, equity_share_capital,
                               book_equity, revenue, current_debt,
                               noncurrent_debt, cash, ebitda_proxy):
    """Calculate market multiples only from dated price and reported capital inputs.

    Equity share capital and market capitalisation are INR crore. Dividing
    capital by face value yields crore shares. EV/EBITDA is deliberately a
    PBT-derived proxy because the source dataset does not standardise EBIT.
    """
    price, face_value = number(price), number(face_value)
    capital = number(equity_share_capital)
    shares_crore = safe_div(capital, face_value) if face_value and face_value > 0 else None
    market_cap_crore = price * shares_crore if price is not None and shares_crore is not None else None
    p_b = safe_div(market_cap_crore, book_equity)
    p_s = safe_div(market_cap_crore, revenue)
    ev_crore = None
    if (market_cap_crore is not None and number(current_debt) is not None
            and number(noncurrent_debt) is not None and number(cash) is not None):
        ev_crore = market_cap_crore + number(current_debt) + number(noncurrent_debt) - number(cash)
    ev_ebitda = safe_div(ev_crore, ebitda_proxy) if number(ebitda_proxy) and number(ebitda_proxy) > 0 else None
    return {
        "shares_outstanding_crore": shares_crore,
        "market_cap_crore": market_cap_crore,
        "enterprise_value_crore": ev_crore,
        "pb": p_b, "ps": p_s, "ev_ebitda_pbt_proxy": ev_ebitda,
    }


def ratio(name, value, unit="%", formula="", inputs=None):
    return {
        "name": name,
        "company_value": round(value, 4) if value is not None else None,
        "unit": unit,
        "calculation_status": "calculated" if value is not None else "insufficient_reported_inputs",
        "formula": formula,
        "inputs": inputs or [],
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
            current_assets = first_number(reported, "total_current_assets", "current_assets")
            current_liabilities = first_number(reported, "total_current_liabilities", "current_liabilities")
            inventory = first_number(reported, "inventories", "inventory")
            current_debt = first_number(reported, "current_borrowings", "short_term_debt")
            noncurrent_debt = first_number(reported, "non_current_borrowings", "long_term_debt")
            cash = first_number(reported, "cash_and_equivalents", "cash")
            finance_costs = first_number(reported, "finance_costs", "interest_expense")
            depreciation = first_number(reported, "depreciation_amortisation", "depreciation")
            capex = first_number(reported, "capex", "capital_expenditure")
            # Missing debt components must not be treated as zero.
            total_debt = (current_debt + noncurrent_debt
                          if current_debt is not None and noncurrent_debt is not None
                          else None)
            ebit_proxy = (number(reported.get("pbt")) + finance_costs
                          if number(reported.get("pbt")) is not None and finance_costs is not None
                          else None)
            capital_employed = (assets - current_liabilities
                                if assets is not None and current_liabilities is not None
                                else None)
            fcf = (number(reported.get("cfo")) - abs(capex)
                   if number(reported.get("cfo")) is not None and capex is not None else None)
            ebitda_proxy = (number(reported.get("pbt")) + finance_costs + depreciation
                            if number(reported.get("pbt")) is not None
                            and finance_costs is not None and depreciation is not None else None)
            ratios = [
                ratio("NET MARGIN", pct(profit, revenue),
                      formula="Net profit / revenue × 100", inputs=["profit", "revenue"]),
                ratio("ROA", pct(profit, assets),
                      formula="Net profit / year-end total assets × 100 (source dataset methodology)",
                      inputs=["profit", "assets"]),
                ratio("ROE", pct(profit, equity),
                      formula="Net profit / year-end total equity × 100 (source dataset methodology; average equity preferred where available)",
                      inputs=["profit", "equity"]),
                ratio("ROCE (EBIT PROXY)", pct(ebit_proxy, capital_employed),
                      formula="(PBT + finance costs) / (total assets - current liabilities) × 100; EBIT proxy because standardised EBIT is not mapped",
                      inputs=["pbt", "finance_costs", "total_assets", "total_current_liabilities"]),
                ratio("EQUITY / ASSETS", pct(equity, assets),
                      formula="Year-end total equity / total assets × 100", inputs=["equity", "assets"]),
                ratio("REVENUE GROWTH",
                      pct(revenue - number(previous.get("revenue")), number(previous.get("revenue")))
                      if safe and revenue is not None and consecutive and previous
                      and number(previous.get("revenue")) not in (None, 0) else None,
                      formula="Revenue change / immediately prior-year revenue × 100",
                      inputs=["revenue (current and immediately prior year)"]),
                ratio("CURRENT RATIO", safe_div(current_assets, current_liabilities), unit="x",
                      formula="Reported total current assets / reported total current liabilities",
                      inputs=["total_current_assets", "total_current_liabilities"]),
                ratio("QUICK RATIO",
                      safe_div(current_assets - inventory, current_liabilities)
                      if current_assets is not None and inventory is not None else None, unit="x",
                      formula="(Reported current assets - inventory) / current liabilities",
                      inputs=["total_current_assets", "inventories", "total_current_liabilities"]),
                ratio("DEBT / EQUITY", safe_div(total_debt, equity), unit="x",
                      formula="Current and non-current borrowings / shareholders equity",
                      inputs=["current_borrowings", "non_current_borrowings", "equity"]),
                ratio("NET DEBT", total_debt - cash if total_debt is not None and cash is not None else None,
                      unit="INR crore", formula="Current + non-current borrowings - cash and equivalents",
                      inputs=["current_borrowings", "non_current_borrowings", "cash_and_equivalents"]),
                ratio("INTEREST COVERAGE (PBT PROXY)",
                      safe_div(number(reported.get("pbt")) + finance_costs, finance_costs)
                      if number(reported.get("pbt")) is not None and finance_costs is not None else None,
                      unit="x", formula="(PBT + finance costs) / finance costs; proxy, not segment EBIT",
                      inputs=["pbt", "finance_costs"]),
                ratio("ASSET TURNOVER", safe_div(revenue, assets), unit="x",
                      formula="Annual revenue / year-end total assets",
                      inputs=["revenue", "assets"]),
                ratio("FREE CASH FLOW", fcf, unit="INR crore",
                      formula="Operating cash flow - absolute reported capital expenditure",
                      inputs=["cfo", "capex"]),
                ratio("FCF MARGIN", pct(fcf, revenue),
                      formula="Free cash flow / revenue × 100",
                      inputs=["cfo", "capex", "revenue"]),
                ratio("EBITDA MARGIN (PROXY)", pct(ebitda_proxy, revenue),
                      formula="(PBT + finance costs + depreciation) / revenue × 100; EBITDA proxy",
                      inputs=["pbt", "finance_costs", "depreciation_amortisation", "revenue"]),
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
        # Rolling growth uses only clean positive endpoints exactly 3 or 5 FYs apart.
        by_year = {int(row["fiscal_year"]): row for row in history
                   if row.get("quality") == "UNFLAGGED" and str(row.get("fiscal_year", "")).isdigit()}
        for row in history:
            year = int(row["fiscal_year"]) if str(row.get("fiscal_year", "")).isdigit() else 0
            current = row.get("reported", {}) or {}
            for metric, field in (("REVENUE", "revenue"), ("NET PROFIT", "profit"), ("EPS", "eps")):
                for period in (3, 5):
                    prior_row = by_year.get(year - period)
                    prior = (prior_row.get("reported", {}) or {}) if prior_row else {}
                    value = cagr_percent(current.get(field), prior.get(field), period) if row.get("quality") == "UNFLAGGED" and prior_row else None
                    row.setdefault("ratios", []).append(ratio(
                        f"{metric} CAGR ({period}Y)", value,
                        formula=f"(({field} current FY / {field} {period} FYs earlier) ^ (1/{period}) - 1) × 100; clean positive endpoints only",
                        inputs=[field, f"{field} {period} fiscal years earlier"],
                    ))
        history_by_basis[basis] = history
    chosen = history_by_basis.get(preferred, [])
    valid = [x for x in chosen if x.get("quality") == "UNFLAGGED"]
    latest = valid[-1] if valid else None
    if latest is None:
        return None
    reported = latest.get("reported", {})
    return {
        "symbol": company.get("symbol"), "company_name": company.get("company_name"),
        "status": "calculated", "fiscal_year": latest.get("fiscal_year"), "currency": "INR",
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
            "equity_share_capital": first_number(reported, "equity_share_capital", "share_capital"),
            "operating_cash_flow": number(reported.get("cfo")),
            "current_assets": first_number(reported, "total_current_assets", "current_assets"),
            "current_liabilities": first_number(reported, "total_current_liabilities", "current_liabilities"),
            "inventory": first_number(reported, "inventories", "inventory"),
            "current_borrowings": first_number(reported, "current_borrowings", "short_term_debt"),
            "non_current_borrowings": first_number(reported, "non_current_borrowings", "long_term_debt"),
            "cash_and_equivalents": first_number(reported, "cash_and_equivalents", "cash"),
            "capital_expenditure": first_number(reported, "capex", "capital_expenditure"),
            "finance_costs": first_number(reported, "finance_costs", "interest_expense"),
            "depreciation_amortisation": first_number(reported, "depreciation_amortisation", "depreciation"),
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
        "methodology": "Annual-report values are INR crore except EPS as printed. Flagged scale-outlier years are excluded from ratios. ROA/ROE use year-end balances. Market multiples are calculated later only when official NSE face value and dated EOD price are available.",
    }


def build(output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    companies = {}
    # Use the latest actual NSE cash-equity EOD close and the official
    # security-master face value. Face value is never guessed from the symbol.
    market_prices = {}
    face_values = {}
    universe_path = out / "market_universe.csv"
    if universe_path.is_file():
        universe = pd.read_csv(universe_path, low_memory=False)
        if {"symbol", "face_value"}.issubset(universe.columns):
            universe["symbol"] = universe["symbol"].astype(str).str.strip().str.upper()
            universe["face_value"] = pd.to_numeric(universe["face_value"], errors="coerce")
            if "instrument_type" in universe:
                universe = universe[universe["instrument_type"].astype(str).str.upper().eq("CASH")]
            if "asset_class" in universe:
                universe = universe[universe["asset_class"].astype(str).str.upper().eq("EQUITY")]
            if "series" in universe and universe["series"].astype(str).str.upper().eq("EQ").any():
                universe = universe[universe["series"].astype(str).str.upper().eq("EQ")]
            universe = universe.dropna(subset=["face_value"]).sort_values("symbol")
            # If one NSE symbol maps to conflicting active equity face values,
            # withhold the market-cap calculation rather than choose arbitrarily.
            for symbol, group in universe.groupby("symbol", sort=False):
                values = sorted(set(float(x) for x in group["face_value"] if float(x) > 0))
                if len(values) == 1:
                    face_values[symbol] = values[0]
    price_path = out / "equities.csv"
    if price_path.is_file():
        prices = pd.read_csv(price_path, usecols=["trading_date", "symbol", "close"], low_memory=False)
        prices["trading_date"] = pd.to_datetime(prices["trading_date"], errors="coerce")
        prices["close"] = pd.to_numeric(prices["close"], errors="coerce")
        prices["symbol"] = prices["symbol"].astype(str).str.strip().str.upper()
        prices = prices.dropna(subset=["trading_date", "close"])
        prices = prices[prices["close"] > 0].sort_values("trading_date")
        for row in prices.groupby("symbol", sort=False).tail(1).to_dict("records"):
            market_prices[row["symbol"]] = {
                "close": float(row["close"]),
                "date": row["trading_date"].date().isoformat(),
                "face_value": face_values.get(row["symbol"]),
            }
    annual_path = out / "annual_report_financials.json"
    annual_payload = json.loads(annual_path.read_text(encoding="utf-8")) if annual_path.exists() else {}
    annual_companies = annual_payload.get("companies", {}) if isinstance(annual_payload, dict) else {}

    # Reconcile the independent NSE XBRL feed without overwriting extracted
    # annual-report values. Raw concepts remain unmapped until taxonomy-aware
    # validation is implemented; source, period, context, units and filing URL
    # are retained so later mapping can be audited.
    xbrl_path = out / "nse_financial_facts.json"
    xbrl_facts = json.loads(xbrl_path.read_text(encoding="utf-8")) if xbrl_path.exists() else []
    xbrl_by_symbol = {}
    for fact in xbrl_facts if isinstance(xbrl_facts, list) else []:
        symbol_key = str(fact.get("symbol", "")).strip().upper()
        if symbol_key:
            xbrl_by_symbol.setdefault(symbol_key, []).append(fact)

    annual_imported = 0
    xbrl_matched_companies = 0
    xbrl_matched_facts = 0
    xbrl_unmatched_symbols = sorted(set(xbrl_by_symbol) - {str(x).upper() for x in annual_companies})
    pe_calculated = 0
    for symbol, company in annual_companies.items():
        converted = annual_dataset_company(company)
        if converted:
            matched_xbrl = xbrl_by_symbol.get(str(symbol).upper(), [])
            if matched_xbrl:
                xbrl_matched_companies += 1
                xbrl_matched_facts += len(matched_xbrl)
            converted["source_reconciliation"] = {
                "match_key": "NSE symbol; statement basis, context, period and unit retained per fact",
                "annual_dataset": {
                    "source": company.get("source"),
                    "source_url": company.get("source_url"),
                    "dataset_commit": company.get("dataset_commit"),
                    "license": company.get("dataset_license"),
                },
                "nse_official_xbrl": {
                    "status": "raw_facts_attached" if matched_xbrl else "no_matched_facts",
                    "facts_count": len(matched_xbrl),
                    "facts": matched_xbrl,
                    "mapping_status": "NOT_MAPPED_TO_STANDARD_METRICS",
                },
                "conflict_policy": "No source overwrites another. Raw XBRL is retained separately; conflicting facts require taxonomy, period, basis and unit reconciliation before calculation.",
            }
            market = market_prices.get(str(symbol).upper())
            eps = number(converted.get("reported_facts", {}).get("eps"))
            pe_value = None
            if market and eps is not None and eps > 0:
                pe_value = safe_div(market["close"], eps)
                if pe_value is not None and pe_value > 0:
                    pe_calculated += 1
            facts = converted.get("reported_facts", {})
            finance_costs = number(facts.get("finance_costs"))
            depreciation = number(facts.get("depreciation_amortisation"))
            pbt = number(facts.get("profit_before_tax"))
            ebitda_proxy = (pbt + finance_costs + depreciation
                            if pbt is not None and finance_costs is not None and depreciation is not None else None)
            multiples = calculate_market_multiples(
                market.get("close") if market else None,
                market.get("face_value") if market else None,
                facts.get("equity_share_capital"),
                facts.get("shareholders_equity"),
                facts.get("revenue"),
                facts.get("current_borrowings"),
                facts.get("non_current_borrowings"),
                facts.get("cash_and_equivalents"),
                ebitda_proxy,
            )
            converted.setdefault("key_ratios", {}).setdefault("data", []).extend([
                ratio(
                    "P/E", pe_value, unit="x",
                    formula="Latest available NSE EOD close / latest unflagged annual-report EPS (annual EPS, not TTM).",
                    inputs=["latest NSE EOD close", "latest unflagged annual-report EPS"],
                ),
                ratio(
                    "P/B", multiples["pb"], unit="x",
                    formula="Dated market capitalisation / latest unflagged reported shareholders equity.",
                    inputs=["NSE EOD close", "NSE security-master face value", "reported equity share capital", "reported shareholders equity"],
                ),
                ratio(
                    "P/S", multiples["ps"], unit="x",
                    formula="Dated market capitalisation / latest unflagged annual-report revenue.",
                    inputs=["NSE EOD close", "NSE security-master face value", "reported equity share capital", "reported revenue"],
                ),
                ratio(
                    "EV/EBITDA (PBT PROXY)", multiples["ev_ebitda_pbt_proxy"], unit="x",
                    formula="(Market capitalisation + current borrowings + non-current borrowings - cash) / (PBT + finance costs + depreciation); PBT-based EBITDA proxy.",
                    inputs=["dated NSE EOD close", "NSE security-master face value", "reported equity share capital", "current and non-current borrowings", "cash and equivalents", "PBT", "finance costs", "depreciation"],
                ),
            ])
            converted["market_price_as_of"] = market["date"] if market else None
            converted["market_price"] = market["close"] if market else None
            converted["market_face_value"] = market.get("face_value") if market else None
            converted["shares_outstanding_crore"] = multiples["shares_outstanding_crore"]
            converted["market_cap_crore"] = multiples["market_cap_crore"]
            converted["enterprise_value_crore"] = multiples["enterprise_value_crore"]
            converted["valuation_input_method"] = "Shares outstanding = reported paid-up equity share capital (INR crore) / official NSE security-master face value (INR per share). Market cap and multiples are as of the latest available NSE EOD close. EV/EBITDA uses an explicitly labelled PBT-based EBITDA proxy."
            companies[symbol] = converted
            annual_imported += 1
    # Report only ratios actually emitted by this builder. Keep a per-metric
    # count so the dashboard cannot imply that an unimplemented ratio exists.
    emitted_ratio_names = sorted({
        item.get("name")
        for company in companies.values()
        for item in company.get("key_ratios", {}).get("data", [])
        if item.get("name")
    })
    ratio_coverage = {}
    for name in emitted_ratio_names:
        values = [
            item.get("company_value")
            for company in companies.values()
            for item in company.get("key_ratios", {}).get("data", [])
            if item.get("name") == name
        ]
        ratio_coverage[name] = {
            "companies_with_value": sum(value is not None for value in values),
            "companies_expected": len(companies),
            "unit": next((item.get("unit") for company in companies.values()
                          for item in company.get("key_ratios", {}).get("data", [])
                          if item.get("name") == name), None),
        }
    status = {
        "status": "available" if companies else "unavailable",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "companies": len(companies),
        "annual_report_dataset_companies": annual_imported,
        "annual_report_dataset_commit": annual_payload.get("source_commit") if isinstance(annual_payload, dict) else None,
        "ratios_calculated": emitted_ratio_names,
        "ratio_coverage": ratio_coverage,
        "implemented_annual_statement_ratios": [
            "NET MARGIN", "ROA", "ROE", "ROCE (EBIT PROXY)", "EQUITY / ASSETS", "REVENUE GROWTH", "REVENUE CAGR (3Y)", "REVENUE CAGR (5Y)", "NET PROFIT CAGR (3Y)", "NET PROFIT CAGR (5Y)", "EPS CAGR (3Y)", "EPS CAGR (5Y)", "CURRENT RATIO", "QUICK RATIO", "DEBT / EQUITY", "NET DEBT", "INTEREST COVERAGE (PBT PROXY)", "ASSET TURNOVER", "FREE CASH FLOW", "FCF MARGIN", "EBITDA MARGIN (PROXY)", "P/E", "P/B", "P/S", "EV/EBITDA (PBT PROXY)"
        ],
        "not_implemented_or_waiting_for_inputs": [
            "GROSS MARGIN", "OPERATING MARGIN", "PEG (requires forward EPS growth estimate)",
            "DIVIDEND YIELD (requires dated dividend-per-share/corporate-action data)",
            "PROMOTER / FII / DII HOLDING (requires dated exchange shareholding-pattern filings)",
            "INTEREST COVERAGE (REPORTED EBIT)", "EV/EBITDA (standard EBIT/EBITDA)",
        ],
        "metric_readiness": [
            {"metric": "PEG", "status": "awaiting_forward_growth_estimate", "reason": "No verified forward EPS growth consensus input is connected; historical growth is not substituted for forward growth."},
            {"metric": "DIVIDEND YIELD", "status": "awaiting_dividend_per_share_and_price", "reason": "Requires dividend per share with ex-date alignment to the dated NSE close."},
            {"metric": "PROMOTER / FII / DII HOLDING", "status": "awaiting_shareholding_pattern_feed", "reason": "Requires dated issuer shareholding-pattern filings; no ownership percentages are inferred."},
            {"metric": "ROCE", "status": "calculated_as_ebit_proxy", "reason": "Uses PBT plus finance costs over capital employed; not represented as reported EBIT."},
            {"metric": "3Y / 5Y CAGR", "status": "calculated_where_clean_endpoints_exist", "reason": "Only exact fiscal-year endpoints with positive, unflagged values are used."},
        ],
        "valuation_ratios_waiting_for_market_inputs": ["P/B and P/S where official face value or reported equity share capital is missing", "EV/EBITDA standardisation pending; only PBT-based proxy is emitted where complete inputs exist"],
        "annual_eps_pe_companies_calculated": pe_calculated,
        "market_valuation_methodology": "Market cap is derived only where a positive latest NSE EOD close, positive official NSE security-master face value and positive reported equity share capital are available. Shares outstanding (crore) = paid-up equity share capital (INR crore) / face value (INR/share). P/B and P/S use latest unflagged annual-report book equity and revenue. EV/EBITDA is explicitly labelled a PBT-based proxy and requires both borrowings fields, cash and positive proxy EBITDA. No missing inputs are imputed.",
        "official_nse_xbrl": {
            "raw_fact_count": len(xbrl_facts) if isinstance(xbrl_facts, list) else 0,
            "companies_matched_to_annual_dataset": xbrl_matched_companies,
            "matched_raw_facts": xbrl_matched_facts,
            "symbols_without_annual_dataset_match": xbrl_unmatched_symbols,
            "standardised_metric_mapping": "not_yet_implemented; raw facts preserved without guessing taxonomy mappings",
        },
        "source_reconciliation_policy": "Public CC BY 4.0 annual-report extractions and official NSE XBRL are retained as separate evidence layers. No silent overwrite or unit/basis/period coercion is performed.",
        "pe_methodology": "P/E is annual-EPS P/E, not TTM P/E. P/B and P/S are calculated only when dated market cap can be derived from paid-up equity share capital and official NSE face value. EV/EBITDA is shown only as a clearly labelled PBT-based proxy when both borrowings fields, cash and proxy EBITDA exist. Standard EBIT-based EV/EBITDA remains unimplemented.",
        "coverage_note": "Only ratios listed in ratios_calculated are emitted. Per-ratio populated-company counts are in ratio_coverage. Current and quick ratios require reported current assets, liabilities and inventory; debt ratios require both reported borrowings components and equity (a missing component is not assumed zero); FCF requires reported CFO and capex. ROCE, EBITDA and interest coverage are explicitly labelled PBT-based EBIT/EBITDA proxies because PBT may include non-operating income. 3Y/5Y CAGRs require exact positive unflagged endpoints. PEG, dividend yield and ownership mix await forward-growth, corporate-action and shareholding-pattern inputs. The annual-report extraction dataset is not independently verified against original issuer PDFs in this pipeline; flagged years are excluded. Unimplemented ratios are not presented as calculated.",
    }
    payload = {"status": status["status"], "generated_at_utc": status["generated_at_utc"],
               "coverage": status, "companies": companies}
    (out / "fundamentals_data.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    (out / "fundamentals_calculation_status.json").write_text(
        json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"NSE FUNDAMENTALS CALCULATOR: {len(companies)} companies; {annual_imported} from attributed NSE annual-report dataset; {pe_calculated} annual-EPS P/E values calculated")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.output_dir)
