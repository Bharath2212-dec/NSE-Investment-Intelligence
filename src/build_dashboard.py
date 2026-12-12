import json
from pathlib import Path

import numpy as np
import pandas as pd


def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def build(input_csv, output_dir):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(input_csv, parse_dates=["trading_date"])
    df = df[df["series"].eq("EQ")].copy()
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce")
    df["turnover"] = pd.to_numeric(df["turnover"], errors="coerce")
    df = df.dropna(subset=["trading_date", "symbol", "close"])
    df = df[df["close"] > 0].sort_values(["symbol", "trading_date"])
    df = df.drop_duplicates(["symbol", "trading_date"], keep="last")

    records = []
    for symbol, group in df.groupby("symbol", sort=False):
        g = group.sort_values("trading_date")
        close = g["close"].astype(float)
        if len(close) < 60:
            continue
        last = float(close.iloc[-1])
        prev = float(close.iloc[-2]) if len(close) > 1 else np.nan
        ret1 = (last / close.iloc[-2] - 1) * 100 if len(close) >= 2 else np.nan
        ret20 = (last / close.iloc[-21] - 1) * 100 if len(close) >= 21 else np.nan
        ret60 = (last / close.iloc[-61] - 1) * 100 if len(close) >= 61 else np.nan
        ret120 = (last / close.iloc[-121] - 1) * 100 if len(close) >= 121 else np.nan
        sma20 = close.tail(20).mean()
        sma50 = close.tail(50).mean()
        sma100 = close.tail(100).mean() if len(close) >= 100 else np.nan
        sma200 = close.tail(200).mean() if len(close) >= 200 else np.nan
        daily = close.pct_change().dropna()
        vol20 = daily.tail(20).std() * np.sqrt(252) * 100 if len(daily) >= 20 else np.nan
        vol60 = daily.tail(60).std() * np.sqrt(252) * 100 if len(daily) >= 60 else np.nan
        downside = daily[daily < 0]
        downside_vol = downside.std() * np.sqrt(252) * 100 if len(downside) > 1 else np.nan
        max_dd = ((close / close.cummax()) - 1).tail(200).min() * 100
        avg_turnover = g["turnover"].tail(20).median()
        latest = g.iloc[-1]
        score = 0.0
        score += np.clip((ret60 if pd.notna(ret60) else 0) + 10, 0, 30) / 30 * 25
        score += (25 if last > sma20 > sma50 else 12 if last > sma20 else 0)
        score += (10 if pd.notna(sma200) and last > sma200 else 0)
        score += (10 if pd.notna(rsi(close).iloc[-1]) and 45 <= rsi(close).iloc[-1] <= 70 else 4)
        score += (15 if pd.notna(avg_turnover) and avg_turnover >= 5_000_000 else
                  10 if pd.notna(avg_turnover) and avg_turnover >= 1_000_000 else 0)
        score += (15 if pd.notna(vol20) and vol20 < 30 else
                  9 if pd.notna(vol20) and vol20 < 45 else 3)
        score += (10 if max_dd > -20 else 5 if max_dd > -35 else 0)
        rsi_value = rsi(close).iloc[-1]
        records.append({
            "symbol": symbol, "trading_date": latest["trading_date"].strftime("%Y-%m-%d"),
            "close": last, "change_pct": ret1, "return_20d_pct": ret20,
            "return_60d_pct": ret60, "return_120d_pct": ret120,
            "sma20": sma20, "sma50": sma50, "sma100": sma100, "sma200": sma200,
            "rsi14": rsi_value, "volatility_20d_pct": vol20,
            "volatility_60d_pct": vol60, "downside_volatility_pct": downside_vol,
            "max_drawdown_200d_pct": max_dd, "median_turnover_20d": avg_turnover,
            "volume": latest.get("volume", np.nan), "score": round(score, 2),
            "sessions": len(g)
        })

    metrics = pd.DataFrame(records)
    if metrics.empty:
        raise SystemExit("No symbols had sufficient valid history for analysis.")
    metrics = metrics.sort_values(["score", "median_turnover_20d"], ascending=False)
    metrics.to_csv(output / "stock_metrics.csv", index=False)
    metrics.head(50).to_csv(output / "top50_watchlist.csv", index=False)

    snapshot = metrics.replace({np.nan: None}).to_dict(orient="records")
    summary = {
        "as_of": str(metrics["trading_date"].max()),
        "stocks_analysed": int(len(metrics)),
        "stocks_with_200_sessions": int((metrics["sessions"] >= 200).sum()),
        "positive_day": int((metrics["change_pct"] > 0).sum()),
        "negative_day": int((metrics["change_pct"] < 0).sum()),
        "top50": snapshot[:50],
        "universe": snapshot
    }
    (output / "dashboard_data.json").write_text(json.dumps(summary, allow_nan=False), encoding="utf-8")

    html = r"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NSE Investment Intelligence</title><script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
:root{color-scheme:dark;--bg:#080d18;--panel:#111a2b;--line:#25344b;--muted:#91a1b8;--text:#edf3ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px Inter,Arial,sans-serif}
header{padding:22px 26px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
h1{font-size:22px;margin:0 0 5px}.muted{color:var(--muted)}.wrap{padding:20px;max-width:1800px;margin:auto}
.grid{display:grid;grid-template-columns:repeat(4,minmax(150px,1fr));gap:14px}.card,.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}
.kpi{font-size:25px;font-weight:700;margin-top:8px}.layout{display:grid;grid-template-columns:1.4fr 1fr;gap:14px;margin-top:14px}
.panel h2{font-size:15px;margin:0 0 12px}.chart{height:390px}.wide{grid-column:1/-1}
input{background:#0b1424;border:1px solid var(--line);border-radius:8px;color:var(--text);padding:10px;width:min(100%,320px)}
table{border-collapse:collapse;width:100%;font-size:12px}th,td{text-align:right;padding:10px 8px;border-bottom:1px solid var(--line);white-space:nowrap}th:first-child,td:first-child{text-align:left}th{color:var(--muted);position:sticky;top:0;background:var(--panel)}
.tablebox{overflow:auto;max-height:520px}.pos{color:#34d399}.neg{color:#fb7185}.tag{border:1px solid var(--line);border-radius:20px;padding:5px 9px;color:var(--muted)}
@media(max-width:850px){.grid{grid-template-columns:repeat(2,1fr)}.layout{grid-template-columns:1fr}.chart{height:330px}}
</style></head><body><header><div><h1>NSE INVESTMENT INTELLIGENCE</h1><div class="muted">Automated end-of-day market research • Cash equities • Not an execution terminal</div></div><div class="tag" id="asof">Loading data…</div></header>
<div class="wrap"><section class="grid">
<div class="card"><div class="muted">Stocks analysed</div><div class="kpi" id="universe">—</div></div>
<div class="card"><div class="muted">Positive today</div><div class="kpi pos" id="up">—</div></div>
<div class="card"><div class="muted">Negative today</div><div class="kpi neg" id="down">—</div></div>
<div class="card"><div class="muted">With 200 sessions</div><div class="kpi" id="history">—</div></div>
</section><section class="layout">
<div class="panel"><h2>Market heatmap • daily change</h2><div id="heat" class="chart"></div></div>
<div class="panel"><h2>Top research-ranked stocks</h2><div id="leaders" class="chart"></div></div>
<div class="panel wide"><h2>Stock research table</h2><input id="search" placeholder="Search symbol…" /><div class="tablebox"><table><thead><tr><th>Symbol</th><th>Close ₹</th><th>Day %</th><th>20D %</th><th>60D %</th><th>RSI</th><th>Volatility %</th><th>Drawdown %</th><th>Score /100</th></tr></thead><tbody id="rows"></tbody></table></div></div>
<div class="panel wide"><h2>Price trend • select a stock</h2><div class="muted">Trend charts and full price history are added in the next dashboard iteration. This view currently ranks the latest validated snapshot.</div></div>
</section><p class="muted">Scores are transparent screening indicators, not personalised buy/sell advice or guaranteed forecasts. Prices and indicators are based on the latest available NSE end-of-day data.</p></div>
<script>
fetch('dashboard_data.json').then(r=>r.json()).then(d=>{
document.getElementById('asof').textContent='DATA AS OF '+d.as_of;
document.getElementById('universe').textContent=d.stocks_analysed.toLocaleString();
document.getElementById('up').textContent=d.positive_day.toLocaleString();
document.getElementById('down').textContent=d.negative_day.toLocaleString();
document.getElementById('history').textContent=d.stocks_with_200_sessions.toLocaleString();
const u=d.universe;
Plotly.newPlot('heat',[{type:'treemap',labels:u.map(x=>x.symbol),parents:u.map(x=>''),values:u.map(x=>Math.max(1,Math.log10(Math.max(1,x.median_turnover_20d||1))*10)),marker:{colors:u.map(x=>x.change_pct||0),colorscale:[[0,'#be3455'],[0.5,'#26364f'],[1,'#079669']],cmid:0,colorbar:{title:'Day %'}},text:u.map(x=>(x.change_pct||0).toFixed(2)+'%'),hovertemplate:'%{label}<br>Day: %{text}<extra></extra>'}],{paper_bgcolor:'#111a2b',plot_bgcolor:'#111a2b',font:{color:'#edf3ff'},margin:{t:5,l:5,r:5,b:5}});
const top=d.top50.slice(0,20);
Plotly.newPlot('leaders',[{type:'bar',orientation:'h',y:top.map(x=>x.symbol).reverse(),x:top.map(x=>x.score).reverse(),marker:{color:top.map(x=>x.score).reverse(),colorscale:'Tealgrn'},hovertemplate:'%{y}<br>Score %{x}<extra></extra>'}],{paper_bgcolor:'#111a2b',plot_bgcolor:'#111a2b',font:{color:'#edf3ff'},margin:{t:5,l:65,r:10,b:30},xaxis:{range:[0,100],gridcolor:'#25344b'},yaxis:{gridcolor:'#25344b'}});
const body=document.getElementById('rows');
function render(q=''){body.innerHTML=u.filter(x=>x.symbol.toLowerCase().includes(q)).slice(0,500).map(x=>'<tr><td>'+x.symbol+'</td><td>'+Number(x.close).toFixed(2)+'</td><td class="'+(x.change_pct>=0?'pos':'neg')+'">'+Number(x.change_pct).toFixed(2)+'</td><td>'+Number(x.return_20d_pct).toFixed(2)+'</td><td>'+Number(x.return_60d_pct).toFixed(2)+'</td><td>'+Number(x.rsi14).toFixed(1)+'</td><td>'+Number(x.volatility_20d_pct).toFixed(1)+'</td><td>'+Number(x.max_drawdown_200d_pct).toFixed(1)+'</td><td>'+x.score.toFixed(1)+'</td></tr>').join('')}
render();document.getElementById('search').addEventListener('input',e=>render(e.target.value.toLowerCase()));
}).catch(e=>{document.getElementById('asof').textContent='DATA LOAD ERROR';console.error(e)});
</script></body></html>"""
    (output / "dashboard.html").write_text(html, encoding="utf-8")
    print("DASHBOARD BUILD SUCCESSFUL")
    print("Stocks analysed:", len(metrics))
    print("Stocks with 200 sessions:", int((metrics["sessions"] >= 200).sum()))
    print("Dashboard:", output / "dashboard.html")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/equities.csv")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.input, args.output_dir)
