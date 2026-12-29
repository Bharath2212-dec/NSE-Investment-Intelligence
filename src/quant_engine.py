import json
from pathlib import Path

import numpy as np
import pandas as pd


TRADING_DAYS = 252
RISK_FREE_RATE = 0.06  # configurable assumption; shown in dashboard methodology


def _safe_float(value):
    return None if pd.isna(value) or not np.isfinite(value) else float(value)


def _rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def _adx(high, low, close, period=14):
    up = high.diff()
    down = -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    prev_close = close.shift()
    tr = pd.concat([(high - low), (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    plus_di = 100 * plus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan)
    minus_di = 100 * minus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1 / period, adjust=False).mean(), atr


def _metrics_for_symbol(group):
    g = group.sort_values("trading_date").copy()
    close = g["close"].astype(float)
    high = g["high"].astype(float)
    low = g["low"].astype(float)
    volume = g["volume"].astype(float)
    turnover = g["turnover"].astype(float)
    ret = close.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    if len(close) < 60 or len(ret) < 50:
        return None

    last = close.iloc[-1]
    prev = close.iloc[-2]
    sma = {n: close.rolling(n).mean().iloc[-1] if len(close) >= n else np.nan
           for n in (20, 50, 100, 200)}
    rsi = _rsi(close)
    macd = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
    macd_signal = macd.ewm(span=9, adjust=False).mean()
    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    adx, atr = _adx(high, low, close)

    def period_return(n):
        return (last / close.iloc[-(n + 1)] - 1) * 100 if len(close) > n else np.nan

    daily_rf = (1 + RISK_FREE_RATE) ** (1 / TRADING_DAYS) - 1
    r20 = ret.tail(20)
    r60 = ret.tail(60)
    r126 = ret.tail(126)
    r200 = ret.tail(200)
    vol20 = r20.std(ddof=1) * np.sqrt(TRADING_DAYS) * 100 if len(r20) >= 10 else np.nan
    vol60 = r60.std(ddof=1) * np.sqrt(TRADING_DAYS) * 100 if len(r60) >= 30 else np.nan
    downside = r60[r60 < 0]
    downside_vol = downside.std(ddof=1) * np.sqrt(TRADING_DAYS) * 100 if len(downside) >= 2 else np.nan
    sharpe = ((r60.mean() - daily_rf) / r60.std(ddof=1) * np.sqrt(TRADING_DAYS)) if len(r60) >= 30 and r60.std(ddof=1) > 0 else np.nan
    sortino = ((r60.mean() - daily_rf) / downside.std(ddof=1) * np.sqrt(TRADING_DAYS)) if len(r60) >= 30 and len(downside) >= 2 and downside.std(ddof=1) > 0 else np.nan
    wealth = (1 + ret.tail(200)).cumprod()
    peak = wealth.cummax()
    drawdown = wealth / peak - 1
    max_dd = drawdown.min() * 100 if len(drawdown) else np.nan
    ulcer = np.sqrt(np.mean(np.square(drawdown * 100))) if len(drawdown) else np.nan
    var95 = np.quantile(r60, 0.05) * 100 if len(r60) >= 30 else np.nan
    cvar95 = r60[r60 <= np.quantile(r60, 0.05)].mean() * 100 if len(r60) >= 30 else np.nan
    skew = r60.skew() if len(r60) >= 30 else np.nan
    kurt = r60.kurt() if len(r60) >= 30 else np.nan
    avg_turnover = turnover.tail(20).median()
    avg_volume = volume.tail(20).median()
    volume_ratio = volume.iloc[-1] / volume.tail(20).median() if volume.tail(20).median() > 0 else np.nan
    atr_pct = atr.iloc[-1] / last * 100 if pd.notna(atr.iloc[-1]) and last > 0 else np.nan
    bb_width = ((bb_mid.iloc[-1] + 2 * bb_std.iloc[-1]) -
                (bb_mid.iloc[-1] - 2 * bb_std.iloc[-1])) / bb_mid.iloc[-1] * 100 if pd.notna(bb_mid.iloc[-1]) and bb_mid.iloc[-1] else np.nan
    bb_pct = (last - (bb_mid.iloc[-1] - 2 * bb_std.iloc[-1])) / (4 * bb_std.iloc[-1]) if pd.notna(bb_std.iloc[-1]) and bb_std.iloc[-1] else np.nan
    recent_high = high.tail(200).max()
    distance_high = (last / recent_high - 1) * 100 if recent_high else np.nan
    ret_1m, ret_3m, ret_6m, ret_200 = period_return(21), period_return(63), period_return(126), period_return(200)
    ret_1y, ret_3y, ret_5y = period_return(252), period_return(756), period_return(1249)
    full_wealth = (1 + ret).cumprod()
    full_drawdown = full_wealth / full_wealth.cummax() - 1
    max_dd_5y = full_drawdown.min() * 100 if len(full_drawdown) else np.nan
    trend = sum([bool(pd.notna(sma[n]) and last > sma[n]) for n in (20, 50, 100, 200)])
    trend_stack = bool(pd.notna(sma[200]) and sma[20] > sma[50] > sma[100] > sma[200])
    return {
        "symbol": str(g["symbol"].iloc[-1]),
        "trading_date": g["trading_date"].iloc[-1].strftime("%Y-%m-%d"),
        "close": last, "day_change_pct": (last / prev - 1) * 100,
        "return_1m_pct": ret_1m, "return_3m_pct": ret_3m,
        "return_6m_pct": ret_6m, "return_200d_pct": ret_200,
        "return_1y_pct": ret_1y, "return_3y_pct": ret_3y, "return_5y_pct": ret_5y,
        "max_drawdown_full_history_pct": max_dd_5y,
        "sma20": sma[20], "sma50": sma[50], "sma100": sma[100], "sma200": sma[200],
        "trend_alignment_0_4": trend, "bullish_ma_stack": trend_stack,
        "rsi14": rsi.iloc[-1], "macd": macd.iloc[-1],
        "macd_signal": macd_signal.iloc[-1], "macd_histogram": macd.iloc[-1] - macd_signal.iloc[-1],
        "adx14": adx.iloc[-1], "atr14_pct": atr_pct,
        "bollinger_width_pct": bb_width, "bollinger_percent_b": bb_pct,
        "realised_volatility_20d_pct": vol20, "realised_volatility_60d_pct": vol60,
        "downside_volatility_60d_pct": downside_vol, "sharpe_60d": sharpe,
        "sortino_60d": sortino, "max_drawdown_200d_pct": max_dd,
        "ulcer_index_200d": ulcer, "historical_var95_60d_pct": var95,
        "historical_cvar95_60d_pct": cvar95, "return_skew_60d": skew,
        "return_excess_kurtosis_60d": kurt, "median_turnover_20d": avg_turnover,
        "median_volume_20d": avg_volume, "volume_vs_20d_median": volume_ratio,
        "distance_from_200d_high_pct": distance_high,
        "sessions": len(g)
    }


def build(input_csv, output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(input_csv, parse_dates=["trading_date"])
    for col in ["close", "high", "low", "volume", "turnover"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df[df["series"].eq("EQ")].dropna(subset=["trading_date", "symbol", "close"])
    df = df[(df["close"] > 0) & (df["high"] >= df["low"])].copy()
    df = df.sort_values(["symbol", "trading_date"]).drop_duplicates(
        ["symbol", "trading_date"], keep="last")
    groups = {s: g for s, g in df.groupby("symbol", sort=False)}
    daily_returns = pd.DataFrame({
        s: g.set_index("trading_date")["close"].pct_change()
        for s, g in groups.items()
    })
    # Equal-weight universe return is a transparent market proxy, not an official index.
    market_proxy = daily_returns.mean(axis=1, skipna=True)
    records = []
    for symbol, g in groups.items():
        item = _metrics_for_symbol(g)
        if item is None:
            continue
        r = daily_returns[symbol].dropna().tail(60)
        aligned = pd.concat([r, market_proxy], axis=1, join="inner").dropna().tail(60)
        if len(aligned) >= 30 and aligned.iloc[:, 1].var() > 0:
            beta = aligned.iloc[:, 0].cov(aligned.iloc[:, 1]) / aligned.iloc[:, 1].var()
            corr = aligned.iloc[:, 0].corr(aligned.iloc[:, 1])
        else:
            beta, corr = np.nan, np.nan
        item["beta_60d_vs_equal_weight_proxy"] = beta
        item["correlation_60d_vs_equal_weight_proxy"] = corr
        item["relative_strength_3m_pct"] = (
            item["return_3m_pct"] -
            ((1 + market_proxy.tail(63).dropna()).prod() - 1) * 100
            if len(market_proxy.tail(63).dropna()) >= 40 else np.nan
        )
        for horizon, label in ((21, "1m"), (63, "3m"), (126, "6m")):
            forward = (g["close"].shift(-horizon) / g["close"] - 1).replace([np.inf, -np.inf], np.nan).dropna() * 100
            item["forecast_" + label + "_median_pct"] = float(forward.median()) if len(forward) else np.nan
            item["forecast_" + label + "_bear_pct"] = float(forward.quantile(0.25)) if len(forward) else np.nan
            item["forecast_" + label + "_bull_pct"] = float(forward.quantile(0.75)) if len(forward) else np.nan
            item["forecast_" + label + "_prob_positive_pct"] = float((forward > 0).mean() * 100) if len(forward) else np.nan
            item["forecast_" + label + "_samples"] = int(len(forward))
        records.append(item)

    m = pd.DataFrame(records)
    if m.empty:
        raise SystemExit("No securities have enough valid data for quantitative analysis.")

    # Cross-sectional percentile ranks: comparable only within today's eligible EQ universe.
    def pct_rank(col, higher=True):
        return m[col].rank(pct=True, ascending=higher).fillna(0.5) * 100

    m["momentum_score"] = (
        0.35 * pct_rank("return_6m_pct") +
        0.25 * pct_rank("return_3m_pct") +
        0.20 * pct_rank("return_1m_pct") +
        0.20 * pct_rank("relative_strength_3m_pct")
    )
    m["trend_score"] = (
        0.35 * pct_rank("trend_alignment_0_4") +
        0.35 * pct_rank("distance_from_200d_high_pct") +
        0.30 * pct_rank("adx14")
    )
    m["risk_score"] = (
        0.25 * pct_rank("sharpe_60d") +
        0.20 * pct_rank("sortino_60d") +
        0.20 * pct_rank("realised_volatility_60d_pct", higher=False) +
        0.20 * pct_rank("max_drawdown_200d_pct") +
        0.15 * pct_rank("ulcer_index_200d", higher=False)
    )
    m["liquidity_score"] = pct_rank("median_turnover_20d")
    m["stability_score"] = (
        0.50 * pct_rank("realised_volatility_20d_pct", higher=False) +
        0.30 * pct_rank("downside_volatility_60d_pct", higher=False) +
        0.20 * pct_rank("historical_cvar95_60d_pct")
    )
    regime_payload = {}
    regime_path = out / "market_regime.json"
    if regime_path.is_file():
        try:
            regime_payload = json.loads(regime_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            regime_payload = {}
    regime_name = str(regime_payload.get("current_regime", "TRANSITION")).upper()
    weights = regime_payload.get("factor_weights") or {
        "momentum": 0.20, "trend": 0.20, "risk": 0.22,
        "liquidity": 0.16, "stability": 0.22,
    }
    required_weights = {"momentum", "trend", "risk", "liquidity", "stability"}
    if set(weights) != required_weights or not np.isclose(sum(float(v) for v in weights.values()), 1.0):
        raise SystemExit("Adaptive regime factor weights are missing or not normalised.")
    m["market_regime"] = regime_name
    m["quant_score_0_100"] = sum(
        float(weights[name]) * m[name + "_score"]
        for name in ("momentum", "trend", "risk", "liquidity", "stability")
    ).round(2)

    m["data_quality_flag"] = np.where(m["sessions"] >= 190, "High history coverage",
                               np.where(m["sessions"] >= 126, "Medium history coverage", "Limited history"))
    m["risk_flags"] = m.apply(lambda x: "; ".join(
        ([ "High 60D volatility" ] if pd.notna(x["realised_volatility_60d_pct"]) and x["realised_volatility_60d_pct"] > 60 else []) +
        ([ "Deep 200D drawdown" ] if pd.notna(x["max_drawdown_200d_pct"]) and x["max_drawdown_200d_pct"] < -35 else []) +
        ([ "Low median turnover" ] if pd.notna(x["median_turnover_20d"]) and x["median_turnover_20d"] < 1_000_000 else []) +
        ([ "Overbought RSI" ] if pd.notna(x["rsi14"]) and x["rsi14"] > 75 else []) +
        ([ "Weak trend alignment" ] if x["trend_alignment_0_4"] <= 1 else [])
    ) or "No rule-based flag", axis=1)

    # Transparent end-of-day research signals. These are screening labels, not orders.
    def classify_signal(x):
        checks = {
            "multi-timeframe trend": bool(pd.notna(x["sma50"]) and pd.notna(x["sma200"]) and x["close"] > x["sma50"] > x["sma200"]),
            "positive 3M momentum": bool(pd.notna(x["return_3m_pct"]) and x["return_3m_pct"] > 0),
            "positive 6M momentum": bool(pd.notna(x["return_6m_pct"]) and x["return_6m_pct"] > 0),
            "healthy RSI": bool(pd.notna(x["rsi14"]) and 45 <= x["rsi14"] <= 70),
            "positive risk-adjusted return": bool(pd.notna(x["sharpe_60d"]) and x["sharpe_60d"] > 0),
            "adequate liquidity": bool(pd.notna(x["median_turnover_20d"]) and x["median_turnover_20d"] >= 2_000_000),
            "acceptable drawdown": bool(pd.notna(x["max_drawdown_200d_pct"]) and x["max_drawdown_200d_pct"] > -25),
        }
        buy_count = sum(checks.values())
        sell_checks = {
            "below 50-day average": bool(pd.notna(x["sma50"]) and x["close"] < x["sma50"]),
            "below 200-day average": bool(pd.notna(x["sma200"]) and x["close"] < x["sma200"]),
            "negative 3M momentum": bool(pd.notna(x["return_3m_pct"]) and x["return_3m_pct"] < 0),
            "negative 6M momentum": bool(pd.notna(x["return_6m_pct"]) and x["return_6m_pct"] < 0),
            "negative Sharpe": bool(pd.notna(x["sharpe_60d"]) and x["sharpe_60d"] < 0),
            "severe drawdown": bool(pd.notna(x["max_drawdown_200d_pct"]) and x["max_drawdown_200d_pct"] < -30),
        }
        sell_count = sum(sell_checks.values())
        if x["sessions"] >= 180 and x["quant_score_0_100"] >= 75 and buy_count >= 6 and sell_count <= 1:
            signal = "BUY"
            reasons = [k for k, v in checks.items() if v]
        elif x["sessions"] >= 90 and x["quant_score_0_100"] < 35 and sell_count >= 4:
            signal = "SELL"
            reasons = [k for k, v in sell_checks.items() if v]
        else:
            signal = "HOLD"
            reasons = [k for k, v in checks.items() if v]
            if not reasons:
                reasons = [k for k, v in sell_checks.items() if v]
        return pd.Series({
            "signal": signal,
            "signal_strength_0_7": buy_count if signal == "BUY" else (sell_count if signal == "SELL" else max(buy_count, sell_count)),
            "signal_reasons": "; ".join(reasons) if reasons else "Mixed or insufficient confirmation",
            "buy_conditions_met": buy_count,
            "sell_conditions_met": sell_count,
        })

    signal_cols = m.apply(classify_signal, axis=1)
    m = pd.concat([m, signal_cols], axis=1)

    m = m.sort_values(["quant_score_0_100", "median_turnover_20d"], ascending=False)
    m.to_csv(out / "quantitative_stock_metrics.csv", index=False)
    m.head(50).to_csv(out / "quant_top50_watchlist.csv", index=False)
    m[m["signal"] == "BUY"].to_csv(out / "buy_candidates.csv", index=False)
    m[m["signal"] == "SELL"].to_csv(out / "sell_review.csv", index=False)
    m[m["signal"] == "HOLD"].to_csv(out / "hold_watchlist.csv", index=False)

    # Compact five-year history with one shared trading-date axis.
    history_dates = sorted(df["trading_date"].dropna().unique())[-1250:]
    history_close = {}
    date_index = {pd.Timestamp(day): i for i, day in enumerate(history_dates)}
    eligible_symbols = set(m["symbol"])
    # Preserve legacy ticker history needed to build continuous issuer charts.
    history_aliases = {"ETERNAL": ["ZOMATO"]}
    history_symbols = set(eligible_symbols)
    for current_symbol, aliases in history_aliases.items():
        if current_symbol in eligible_symbols:
            history_symbols.update(aliases)
    for symbol, g in groups.items():
        if symbol in history_symbols:
            values = [None] * len(history_dates)
            for row in g.tail(1250).itertuples():
                idx = date_index.get(pd.Timestamp(row.trading_date))
                if idx is not None:
                    values[idx] = _safe_float(row.close)
            history_close[symbol] = values

    clean = m.replace({np.nan: None}).to_dict(orient="records")
    day_up = int((m["day_change_pct"] > 0).sum())
    day_down = int((m["day_change_pct"] < 0).sum())
    payload = {
        "as_of": str(m["trading_date"].max()),
        "universe_count": int(len(m)),
        "positive_count": day_up,
        "negative_count": day_down,
        "full_history_count": int((m["sessions"] >= 200).sum()),
        "risk_free_rate_assumption": RISK_FREE_RATE,
        "market_regime": regime_payload,
        "adaptive_factor_weights": weights,
        "market_proxy": "Equal-weight average daily return of available EQ symbols; not an official NSE index",
        "methodology": "Cross-sectional percentile factor scores with regime-adaptive composite weights. Current weights are published in adaptive_factor_weights and market_regime. No fundamental or news data included.",
        "stocks": clean,
        "history_years_target": 5,
        "history_file": "quant_history.json",
        "forecast_method": "Historical forward-return analogs: median and 25th/75th percentile of available past forward 21/63/126-session returns; positive-return frequency is descriptive, not calibrated.",
        "history": {}
    }
    history_payload = {
        "as_of": payload["as_of"],
        "history_dates": [pd.Timestamp(x).strftime("%Y-%m-%d") for x in history_dates],
        "history_close": history_close,
        "history_years_target": 5,
    }
    (out / "quant_history.json").write_text(
        json.dumps(history_payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    (out / "quant_dashboard_data.json").write_text(
        json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")

    html = r'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NSE Quantitative Intelligence Terminal</title><script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
:root{color-scheme:dark;--bg:#070c16;--panel:#101a2b;--line:#25364d;--muted:#91a2b9;--text:#edf4ff;--green:#27d6a0;--red:#fb7185;--blue:#65a9ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:13px Inter,Arial,sans-serif}
header{padding:20px 24px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:21px;letter-spacing:1px;margin:0 0 5px}.sub,.muted{color:var(--muted)}.wrap{max-width:1900px;margin:auto;padding:18px}
.kpis{display:grid;grid-template-columns:repeat(6,minmax(125px,1fr));gap:10px}.card,.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px}
.kpi{font-size:24px;font-weight:700;margin-top:7px}.label{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.6px}
.layout{display:grid;grid-template-columns:1.15fr 1fr;gap:12px;margin-top:12px}.wide{grid-column:1/-1}.panel h2{font-size:14px;margin:0 0 10px}.chart{height:340px}.short{height:280px}
.controls{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 12px}input,select{background:#091322;border:1px solid var(--line);border-radius:7px;color:var(--text);padding:9px}
input{min-width:190px}select{min-width:150px}.tablebox{max-height:550px;overflow:auto}
table{border-collapse:collapse;width:100%;font-size:11px}th,td{padding:9px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}th{position:sticky;top:0;background:#142137;color:var(--muted)}
.pos{color:var(--green)}.neg{color:var(--red)}button{background:#172941;border:1px solid #345171;color:var(--text);padding:8px 12px;border-radius:7px;cursor:pointer}
.note{font-size:11px;line-height:1.6;color:var(--muted)}.pill{border:1px solid var(--line);padding:5px 9px;border-radius:20px;color:var(--muted)}
@media(max-width:1050px){.kpis{grid-template-columns:repeat(3,1fr)}}@media(max-width:760px){.kpis{grid-template-columns:repeat(2,1fr)}.layout{grid-template-columns:1fr}.chart{height:300px}.wide{grid-column:auto}}
</style></head><body><header><div><h1>NSE QUANTITATIVE INTELLIGENCE</h1><div class="sub">Institutional-style end-of-day research terminal • NSE cash equities • No trade execution</div></div><div class="pill" id="asof">Loading snapshot…</div></header>
<main class="wrap"><section class="kpis">
<div class="card"><div class="label">Eligible stocks analysed</div><div class="kpi" id="universe">—</div></div>
<div class="card"><div class="label">Positive sessions</div><div class="kpi pos" id="up">—</div></div>
<div class="card"><div class="label">Negative sessions</div><div class="kpi neg" id="down">—</div></div>
<div class="card"><div class="label">200-session history</div><div class="kpi" id="history">—</div></div>
<div class="card"><div class="label">Top quant score</div><div class="kpi" id="topscore">—</div></div>
<div class="card"><div class="label">Median 60D volatility</div><div class="kpi" id="vol">—</div></div>
<div class="card"><div class="label">BUY candidates</div><div class="kpi pos" id="buys">—</div></div>
<div class="card"><div class="label">SELL reviews</div><div class="kpi neg" id="sells">—</div></div>
<div class="card"><div class="label">HOLD</div><div class="kpi" id="holds">—</div></div>
</section><section class="layout">
<div class="panel"><h2>Market breadth • daily return distribution</h2><div id="breadth" class="chart"></div></div>
<div class="panel"><h2>Quant leaders • composite score</h2><div id="leaders" class="chart"></div></div>
<div class="panel"><h2>Risk / return map • 60 sessions</h2><div id="riskmap" class="chart"></div></div>
<div class="panel"><h2>Momentum vs trend strength</h2><div id="momentum" class="chart"></div></div>
<div class="panel wide"><h2>Individual stock deep-dive</h2><div class="controls"><select id="symbol"></select><button id="refresh">Refresh chart</button></div><div id="price" class="chart"></div><div id="stockfacts" class="note"></div></div>
<div class="panel wide"><h2>Full quantitative screening universe</h2><div class="controls"><input id="search" placeholder="Search NSE symbol"><select id="sort"><option value="quant_score_0_100">Composite quant score</option><option value="return_6m_pct">6M momentum</option><option value="sharpe_60d">Sharpe ratio</option><option value="median_turnover_20d">Liquidity</option><option value="realised_volatility_60d_pct">60D volatility</option><option value="max_drawdown_200d_pct">Maximum drawdown</option></select></div><div class="tablebox"><table><thead><tr><th>Symbol</th><th>Signal</th><th>Score</th><th>Why / checks</th><th>6M %</th><th>3M %</th><th>RSI</th><th>ADX</th><th>Sharpe</th><th>Sortino</th><th>Beta*</th><th>60D vol %</th><th>Max DD %</th><th>Turnover ₹</th><th>Risk flags</th></tr></thead><tbody id="rows"></tbody></table></div></div>
<div class="panel wide"><h2>Quant methodology & data limitations</h2><div id="method" class="note"></div></div>
</section></main>
<script>
let DATA;
function chartHistory(symbol){const vals=DATA.history_close?.[symbol]||[];return vals.map((v,i)=>[DATA.history_dates[i],v]).filter(x=>x[1]!=null)}
const fmt=(v,n=2)=>v==null||!Number.isFinite(Number(v))?'—':Number(v).toFixed(n);
function plot(id,traces,layout={}){Plotly.newPlot(id,traces,{paper_bgcolor:'#101a2b',plot_bgcolor:'#101a2b',font:{color:'#edf4ff',size:11},margin:{t:10,l:45,r:15,b:40},xaxis:{gridcolor:'#25364d'},yaxis:{gridcolor:'#25364d'},...layout},{responsive:true,displaylogo:false});}
function selected(){return DATA.stocks.find(x=>x.symbol===document.getElementById('symbol').value)}
function drawStock(){const s=selected();if(!s)return;const h=chartHistory(s.symbol);plot('price',[{x:h.map(x=>x[0]),y:h.map(x=>x[1]),type:'scatter',mode:'lines',name:'Close',line:{color:'#65a9ff',width:2}}],{yaxis:{title:'₹ price',gridcolor:'#25364d'},xaxis:{gridcolor:'#25364d'}});document.getElementById('stockfacts').textContent='SIGNAL '+s.signal+' • '+s.signal_reasons+' • Score '+fmt(s.quant_score_0_100)+' / 100 • 1M '+fmt(s.return_1m_pct)+'% • 3M '+fmt(s.return_3m_pct)+'% • 6M '+fmt(s.return_6m_pct)+'% • 1Y '+fmt(s.return_1y_pct)+'% • 3Y '+fmt(s.return_3y_pct)+'% • 5Y '+fmt(s.return_5y_pct)+'% • RSI '+fmt(s.rsi14)+' • ADX '+fmt(s.adx14)+' • Sharpe '+fmt(s.sharpe_60d)+' • Max 5Y drawdown '+fmt(s.max_drawdown_full_history_pct)+'% • Historical analog 1M median / bear–bull '+fmt(s.forecast_1m_median_pct)+'% / '+fmt(s.forecast_1m_bear_pct)+'% to '+fmt(s.forecast_1m_bull_pct)+'%; positive historical windows '+fmt(s.forecast_1m_prob_positive_pct)+'% ('+s.forecast_1m_samples+' samples). 3M median / bear–bull '+fmt(s.forecast_3m_median_pct)+'% / '+fmt(s.forecast_3m_bear_pct)+'% to '+fmt(s.forecast_3m_bull_pct)+'%. Flags: '+s.risk_flags;}
function renderTable(){const q=document.getElementById('search').value.toLowerCase(),key=document.getElementById('sort').value;const rows=DATA.stocks.filter(x=>x.symbol.toLowerCase().includes(q)).sort((a,b)=>(Number(b[key])||-Infinity)-(Number(a[key])||-Infinity)).slice(0,600);document.getElementById('rows').innerHTML=rows.map(x=>'<tr><td>'+x.symbol+'</td><td class="'+(x.signal==='BUY'?'pos':x.signal==='SELL'?'neg':'')+'">'+x.signal+'</td><td>'+fmt(x.quant_score_0_100)+'</td><td>'+x.signal_reasons+'</td><td>'+fmt(x.return_6m_pct)+'</td><td>'+fmt(x.return_3m_pct)+'</td><td>'+fmt(x.rsi14,1)+'</td><td>'+fmt(x.adx14,1)+'</td><td>'+fmt(x.sharpe_60d)+'</td><td>'+fmt(x.sortino_60d)+'</td><td>'+fmt(x.beta_60d_vs_equal_weight_proxy)+'</td><td>'+fmt(x.realised_volatility_60d_pct)+'</td><td>'+fmt(x.max_drawdown_200d_pct)+'</td><td>'+fmt(x.median_turnover_20d,0)+'</td><td>'+x.risk_flags+'</td></tr>').join('');}
fetch('quant_dashboard_data.json').then(r=>r.json()).then(d=>{DATA=d;const s=d.stocks;document.getElementById('asof').textContent='DATA AS OF '+d.as_of;document.getElementById('universe').textContent=d.universe_count.toLocaleString();document.getElementById('up').textContent=d.positive_count.toLocaleString();document.getElementById('down').textContent=d.negative_count.toLocaleString();document.getElementById('history').textContent=d.full_history_count.toLocaleString();document.getElementById('topscore').textContent=fmt(s[0]?.quant_score_0_100);const vv=s.map(x=>x.realised_volatility_60d_pct).filter(x=>x!=null).sort((a,b)=>a-b);document.getElementById('vol').textContent=fmt(vv[Math.floor(vv.length/2)])+'%';document.getElementById('buys').textContent=s.filter(x=>x.signal==='BUY').length;document.getElementById('sells').textContent=s.filter(x=>x.signal==='SELL').length;document.getElementById('holds').textContent=s.filter(x=>x.signal==='HOLD').length;
plot('breadth',[{x:['Up','Down','Flat'],y:[d.positive_count,d.negative_count,s.length-d.positive_count-d.negative_count],type:'bar',marker:{color:['#27d6a0','#fb7185','#718096']}}],{showlegend:false});
const top=s.slice(0,20).reverse();plot('leaders',[{x:top.map(x=>x.quant_score_0_100),y:top.map(x=>x.symbol),type:'bar',orientation:'h',marker:{color:top.map(x=>x.quant_score_0_100),colorscale:'Viridis'}}],{xaxis:{range:[0,100],gridcolor:'#25364d'}});
plot('riskmap',[{x:s.map(x=>x.realised_volatility_60d_pct),y:s.map(x=>x.return_3m_pct),text:s.map(x=>x.symbol),mode:'markers',type:'scatter',marker:{size:6,color:s.map(x=>x.quant_score_0_100),colorscale:'Viridis',showscale:true,colorbar:{title:'Score'}},hovertemplate:'%{text}<br>Vol %{x:.1f}%<br>3M %{y:.1f}%<extra></extra>'}],{xaxis:{title:'Annualised realised volatility %'},yaxis:{title:'3M return %'}});
plot('momentum',[{x:s.map(x=>x.return_6m_pct),y:s.map(x=>x.adx14),text:s.map(x=>x.symbol),mode:'markers',type:'scatter',marker:{size:6,color:s.map(x=>x.quant_score_0_100),colorscale:'Viridis',showscale:true},hovertemplate:'%{text}<br>6M %{x:.1f}%<br>ADX %{y:.1f}<extra></extra>'}],{xaxis:{title:'6M return %'},yaxis:{title:'ADX 14'}});
const sel=document.getElementById('symbol');s.slice(0,300).forEach(x=>{const o=document.createElement('option');o.value=x.symbol;o.textContent=x.symbol;sel.appendChild(o)});sel.addEventListener('change',drawStock);document.getElementById('refresh').addEventListener('click',drawStock);drawStock();renderTable();document.getElementById('search').addEventListener('input',renderTable);document.getElementById('sort').addEventListener('change',renderTable);
document.getElementById('method').textContent=d.methodology+' Signals are rule-based end-of-day research labels, not personalized recommendations or trade orders. BUY requires at least 6 of 7 confirmations, score >=75 and at least 180 sessions; SELL requires score <35 and at least 4 of 6 bearish conditions; otherwise HOLD. These thresholds are initial hypotheses and must be backtested before use. Risk-free rate assumption: '+(d.risk_free_rate_assumption*100).toFixed(1)+'% p.a. Beta and relative strength use this equal-weight universe proxy: '+d.market_proxy+'. Historical forecast ranges are descriptive historical analogs, not calibrated probabilities or guaranteed targets. Five-year history is daily EOD, not intraday. Current data is price/volume only; it does not contain validated fundamentals, sector classifications, corporate-action-adjusted prices, filings or news. Percentile scores are cross-sectional screens, not forecasts. The 200-session sample is too short to validate a predictive strategy. Before using rankings for investment decisions, we must add corporate-action adjustments, official benchmark returns, fundamentals, out-of-sample backtests, turnover/cost modelling and point-in-time controls.';}).catch(e=>{document.getElementById('asof').textContent='DATA ERROR: '+e.message;});
</script></body></html>'''
    (out / "quant_dashboard.html").write_text(html, encoding="utf-8")
    print("ADVANCED QUANT ENGINE SUCCESSFUL")
    print("Stocks analysed:", len(m))
    print("Full 200-session coverage:", int((m["sessions"] >= 200).sum()))
    print("Top quant score:", float(m["quant_score_0_100"].max()))
    print("Dashboard:", out / "quant_dashboard.html")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/equities.csv")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.input, args.output_dir)
