#!/usr/bin/env python3
"""Split terminal data into on-demand modules and compact public JSON payloads."""
import json
import re
from pathlib import Path

OUT = Path("output")
INDEX = OUT / "index.html"
SOURCE = OUT / "terminal_data.json"

def compact_json(path):
    if path.exists():
        value = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")

def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one {label} anchor, found {count}")
    return text.replace(old, new, 1)

def main():
    if not SOURCE.is_file() or not INDEX.is_file():
        raise SystemExit("Required terminal_data.json or index.html is missing")

    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    modules = {
        "terminal_universe.json": {"universe": data.get("universe", [])},
        "terminal_derivatives.json": {
            "futures": data.get("futures", []),
            "options": data.get("options", []),
            "oi": data.get("oi", []),
            "fo_status": data.get("fo_status", []),
            "fo_parity": data.get("fo_parity", []),
            "fo_parity_status": data.get("fo_parity_status", {"status": "not_built"})
        },
        "terminal_research.json": {
            "fundamentals": data.get("fundamentals", {"status": "not_built", "companies": {}}),
            "supply_chain": data.get("supply_chain", {"coverage": {}, "data_note": "Not supplied"}),
            "market_structure": data.get("market_structure", {"status": "not_built", "companies": {}}),
            "market_regime": data.get("market_regime", {"status": "not_built", "current_regime": "TRANSITION"}),
            "strategy_research": data.get("strategy_research", {"status": "not_built", "strategies": {}})
        },
        "terminal_global.json": {
            "global_companies": data.get("global_companies", []),
            "global_status": data.get("global_status", []),
            "global_financials": data.get("global_financials", []),
            "global_financials_status": data.get("global_financials_status", {"status": "not_built", "records": 0})
        }
    }
    for filename, payload in modules.items():
        (OUT / filename).write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
            encoding="utf-8"
        )

    html = INDEX.read_text(encoding="utf-8")
    loader = r'''
var terminalModulePromises={},terminalModuleLoaded={},R={};
function renderStrategyLab(){
 var p=R.strategy_research||{},strategies=p.strategies||{},root=document.getElementById("strategyLabContent"),note=document.getElementById("strategyLabNote");
 if(!root)return;
 var labels={momentum:"Momentum",mean_reversion:"Mean reversion",trend_following:"Trend following",pairs_trading:"Pairs trading",breakout:"Breakout",market_making:"Market making"};
 var keys=["momentum","mean_reversion","trend_following","pairs_trading","breakout","market_making"];
 root.innerHTML=keys.map(function(k){
  var x=strategies[k]||{},status=x.status||"not_built",count=x.signals!=null?x.signals:x.candidate_pairs;
  var state=status==="screen_available"?"Screen available":status==="candidate_screen_only"?"Candidate screen only":status==="blocked_missing_order_book_data"?"Order-book data required":"Not built";
  var detail=x.description||"No methodology supplied.";
  return "<div class='card'><div class='eyebrow'>"+labels[k]+"</div><b>"+state+"</b><div class='kpi'>"+(count==null?"—":Number(count).toLocaleString())+"</div><p class='note'>"+esc(detail)+"</p></div>";
 }).join("");
 var pairs=strategies.pairs_trading&&strategies.pairs_trading.pairs||[];
 var pairText=pairs.slice(0,5).map(function(x){return x.symbol_a+" / "+x.symbol_b+" · spread z "+x.spread_zscore_126d}).join(" | ");
 if(note)note.textContent=(p.as_of?"As of "+p.as_of+". ":"")+(pairText?"Pairs candidates: "+pairText+". ":"")+"Backtest, walk-forward and transaction-cost validation: "+((p.validation||{}).historical_backtest||"not confirmed")+". "+(p.guardrails||"Research screens only; not validated trading strategies.");
}
function ensureTerminalModule(name){
 if(terminalModuleLoaded[name])return Promise.resolve(true);
 if(terminalModulePromises[name])return terminalModulePromises[name];
 var files={universe:"terminal_universe.json",derivatives:"terminal_derivatives.json",research:"terminal_research.json",global:"terminal_global.json"};
 var file=files[name];
 if(!file)return Promise.resolve(false);
 terminalModulePromises[name]=fetch(file,{cache:"no-cache"}).then(function(r){
  if(!r.ok)throw new Error(name+" data request failed (HTTP "+r.status+")");
  return r.json();
 }).then(function(d){
  if(name==="universe"){
   U=d.universe||[];
   var cats=Array.from(new Set(U.map(function(x){return x.category}).filter(Boolean))).sort();
   var series=Array.from(new Set(U.map(function(x){return String(x.series||x.instrument_type||"")}).filter(Boolean))).sort();
   var cat=document.getElementById("uncategory"),ser=document.getElementById("unseries");
   if(cat)cat.innerHTML="<option value=''>All categories</option>"+cats.map(function(x){return "<option>"+esc(x)+"</option>"}).join("");
   if(ser)ser.innerHTML="<option value=''>All series / types</option>"+series.map(function(x){return "<option>"+esc(x)+"</option>"}).join("");
   universeTable();
   var search=document.getElementById("unsearch"),category=document.getElementById("uncategory"),type=document.getElementById("unseries");
   if(search)search.oninput=universeTable;if(category)category.onchange=universeTable;if(type)type.onchange=universeTable;
  }else if(name==="derivatives"){
   F=d;
   var futures=document.getElementById("futures"),options=document.getElementById("options"),date=document.getElementById("fodate"),status=document.getElementById("fostatus");
   if(futures)futures.textContent=(F.futures||[]).length;
   if(options)options.textContent=(F.options||[]).length;
   if(date)date.textContent=F.fo_status&&F.fo_status[0]?F.fo_status[0].trading_date:"—";
   if(status)status.textContent=F.fo_status&&F.fo_status[0]?F.fo_status[0].status:"Unavailable";
   foTable();oiTable();
   ["fosearch","fotype","oisearch"].forEach(function(id){var el=document.getElementById(id);if(el)el.oninput=el.onchange=id==="fotype"||id==="oiexpiry"?oiTable: id==="fosearch"?foTable:oiTable;});
   var fs=document.getElementById("fosearch"),ft=document.getElementById("fotype"),os=document.getElementById("oisearch"),oe=document.getElementById("oiexpiry");
   if(fs)fs.oninput=foTable;if(ft)ft.onchange=foTable;if(os)os.oninput=oiTable;
   var expiries=Array.from(new Set((F.oi||[]).map(function(x){return String(x.expiry)}))).sort();
   if(oe){oe.innerHTML="<option value=''>All expiries</option>"+expiries.map(function(x){return "<option>"+esc(x)+"</option>"}).join("");oe.onchange=oiTable;}
  }else if(name==="global"){G=d;renderGlobalDirectory();renderGlobalFinancials();
  }else if(name==="research"){R=d;renderStrategyLab();if(selectedCompany&&document.getElementById("company")&&document.getElementById("company").classList.contains("active"))drawCompany(selectedCompany);}
  terminalModuleLoaded[name]=true;
  return true;
 }).catch(function(e){terminalModulePromises[name]=null;console.error("Deferred "+name+" data unavailable:",e);return false;});
 return terminalModulePromises[name];
}
 var G={global_companies:[],global_status:{}};
 function renderGlobalDirectory(){var rows=G.global_companies||[],input=document.getElementById("globalDirectorySearch");if(!input)return;var q=(input.value||"").toLowerCase(),filtered=rows.filter(function(x){return (String(x.company_name||"")+" "+String(x.ticker||"")+" "+String(x.exchange||"")).toLowerCase().includes(q)}).slice(0,500);document.getElementById("globalCount").textContent=rows.length.toLocaleString();document.getElementById("globalRows").innerHTML=filtered.map(function(x){var cik=String(x.cik||"").replace(/\D/g,"").padStart(10,"0");return "<tr><td>"+esc(x.company_name)+"</td><td>"+esc(x.ticker)+"</td><td>"+esc(x.exchange)+"</td><td>"+esc(x.cik)+"</td><td><a target=\"_blank\" rel=\"noopener\" href=\"https://www.sec.gov/edgar/browse/?CIK="+cik+"\">SEC profile ↗</a></td></tr>"}).join("");document.getElementById("globalDirectoryNote").textContent="Showing "+filtered.length.toLocaleString()+" of "+rows.length.toLocaleString()+" SEC issuer records. This directory is not yet a complete worldwide exchange listing.";input.oninput=renderGlobalDirectory;}
 function renderGlobalFinancials(){
  var rows=G.global_financials||[],status=G.global_financials_status||{},search=document.getElementById("globalFinancialsSearch"),year=document.getElementById("globalFinancialYear"),body=document.getElementById("globalFinancialsRows");
  if(!body||!search||!year)return;
  document.getElementById("globalFinancialCount").textContent=Number(status.records||rows.length).toLocaleString();
  var years=Array.from(new Set(rows.map(function(x){return String(x.frame_year||"")}))).filter(Boolean).sort().reverse();
  year.innerHTML="<option value=''>All years</option>"+years.map(function(y){return "<option value='"+esc(y)+"'>"+esc(y)+"</option>"}).join("");
  document.getElementById("globalFinancialsStatus").textContent="Source status: "+String(status.status||"unknown").toUpperCase()+" · "+Number(status.companies_with_facts||0).toLocaleString()+" companies with reported facts · Generated "+String(status.generated_utc||"date unavailable")+". "+String(status.coverage_note||"");
  function draw(){
   var q=String(search.value||"").toLowerCase(),y=year.value;
   var filtered=rows.filter(function(x){return (!y||String(x.frame_year)===y)&&(!q||(String(x.company_name||"")+" "+String(x.ticker||"")+" "+String(x.cik||"")+" "+String(x.metric||"")).toLowerCase().includes(q))});
   body.innerHTML=filtered.slice(0,3000).map(function(x){
    var v=Number(x.value),display=Number.isFinite(v)?v.toLocaleString("en-US",{maximumFractionDigits:0}):"—";
    var link=x.filing_url?'<a href="'+esc(x.filing_url)+'" target="_blank" rel="noopener">Open filing ↗</a>':"—";
    return "<tr><td>"+esc(x.company_name)+"</td><td>"+esc(x.ticker)+"</td><td>"+esc(String(x.metric||"").replace(/_/g," "))+"</td><td>"+esc(x.frame_year)+"</td><td>"+display+"</td><td>"+esc(x.filed_date)+"</td><td>"+esc(x.form)+"</td><td>"+link+"</td></tr>";
   }).join("");
   document.getElementById("globalFinancialsNote").textContent="Showing "+Math.min(filtered.length,3000).toLocaleString()+" of "+filtered.length.toLocaleString()+" matching reported facts. Values are USD as disclosed in the selected SEC XBRL frame; they are not restated or normalised for accounting-policy differences.";
  }
  search.oninput=draw;year.onchange=draw;draw();
 }
 async function searchOpenFIGI(){var ticker=document.getElementById("figiTicker").value.trim(),exchange=document.getElementById("figiExchange").value.trim(),status=document.getElementById("figiStatus"),body=document.getElementById("figiRows");if(!ticker){status.textContent="Enter a ticker or identifier.";return}status.textContent="Mapping instrument…";body.innerHTML="";try{var item={idType:"TICKER",idValue:ticker};if(exchange)item.exchCode=exchange;var response=await fetch("https://api.openfigi.com/v3/mapping",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify([item])});if(!response.ok)throw new Error("OpenFIGI HTTP "+response.status);var data=await response.json(),items=(data[0]&&data[0].data)||[];body.innerHTML=items.map(function(x){return "<tr><td>"+esc(x.figi||"—")+"</td><td>"+esc(x.name||"—")+"</td><td>"+esc(x.securityType||x.securityType2||"—")+"</td><td>"+esc(x.marketSector||"—")+"</td><td>"+esc(x.exchCode||"—")+"</td></tr>"}).join("");status.textContent=items.length+" instrument mapping(s) returned. Multiple share classes/listings may exist; verify exchange and security type before analysis.";}catch(e){status.textContent="OpenFIGI lookup unavailable: "+e.message+". Try again later or use the official OpenFIGI mapping site.";}}
 document.getElementById("figiSearchBtn").onclick=searchOpenFIGI;document.getElementById("figiTicker").addEventListener("keydown",function(e){if(e.key==="Enter")searchOpenFIGI()});
 async function searchGLEIF(){var q=document.getElementById("gleifQuery").value.trim(),status=document.getElementById("gleifStatus"),body=document.getElementById("gleifRows");if(q.length<2){status.textContent="Enter at least two characters.";return}status.textContent="Searching worldwide LEI records…";body.innerHTML="";try{var params=new URLSearchParams();params.set("filter[entity.legalName]",q);params.set("page[size]","20");var response=await fetch("https://api.gleif.org/api/v1/lei-records?"+params.toString(),{headers:{Accept:"application/vnd.api+json"}});if(!response.ok)throw new Error("GLEIF API HTTP "+response.status);var data=await response.json(),items=data.data||[];body.innerHTML=items.map(function(x){var a=x.attributes||{},e=a.entity||{},r=a.registration||{},addr=e.legalAddress||{};return "<tr><td>"+esc(e.legalName&&e.legalName.name||"—")+"</td><td>"+esc(x.id||"—")+"</td><td>"+esc(addr.country||"—")+"</td><td>"+esc(r.status||"—")+"</td><td>"+esc(e.entityCategory||"—")+"</td></tr>"}).join("");status.textContent=items.length+" legal entities returned by GLEIF. LEI entity data is not stock price data.";}catch(e){status.textContent="GLEIF lookup unavailable in this browser session: "+e.message+". SEC issuer directory remains available.";}}
 document.getElementById("gleifSearchBtn").onclick=searchGLEIF;document.getElementById("gleifQuery").addEventListener("keydown",function(e){if(e.key==="Enter")searchGLEIF();});
'''
    html = replace_once(html, 'function openTab(id){document.querySelectorAll(".tab")', loader + '\nfunction openTab(id){document.querySelectorAll(".tab")', "tab loader insertion")
    old_open = 'function openTab(id){document.querySelectorAll(".tab").forEach(function(t){t.classList.remove("active")});var target=document.getElementById(id);if(target)target.classList.add("active");document.querySelectorAll(".side-link[data-tab]").forEach(function(b){b.classList.toggle("active",b.dataset.tab===id)});if(id==="technical")drawTech();if(id==="company"&&selectedCompany)drawCompany(selectedCompany)}'
    new_open = 'function openTab(id){document.querySelectorAll(".tab").forEach(function(t){t.classList.remove("active")});var target=document.getElementById(id);if(target)target.classList.add("active");document.querySelectorAll(".side-link[data-tab]").forEach(function(b){b.classList.toggle("active",b.dataset.tab===id)});if(id==="universe"||id==="company"||id==="ai-desk")ensureTerminalModule("universe");if(id==="global")ensureTerminalModule("global");if(id==="overview")ensureTerminalModule("research");if(id==="fo")ensureTerminalModule("derivatives");if(id==="company"){Promise.all([ensureTerminalModule("universe"),ensureTerminalModule("research")]).then(function(results){if(results.every(Boolean)&&selectedCompany)drawCompany(selectedCompany);});}if(id==="technical")drawTech();}'
    html = replace_once(html, old_open, new_open, "openTab replacement")

    old_search = 'document.getElementById("globalSearch").addEventListener("input",function(){updateSearchSuggestions(this.value)});'
    new_search = 'document.getElementById("globalSearch").addEventListener("input",function(){var input=this;ensureTerminalModule("universe").then(function(ok){if(ok)updateSearchSuggestions(input.value)})});'
    html = replace_once(html, old_search, new_search, "global search listener")

    old_run = 'function runGlobalSearch(){var q=document.getElementById("globalSearch").value;var x=findCompany(q);if(!x){document.getElementById("globalSearch").setCustomValidity("No quantitative stock record found for this search. Try the NSE symbol.");document.getElementById("globalSearch").reportValidity();return}document.getElementById("globalSearch").setCustomValidity("");selectedCompany=x;drawCompany(x);openTab("company")}'
    new_run = 'function runGlobalSearch(){var input=document.getElementById("globalSearch");ensureTerminalModule("universe").then(function(ok){if(!ok)return;var x=findCompany(input.value);if(!x){input.setCustomValidity("No quantitative stock record found for this search. Try the NSE symbol.");input.reportValidity();return}input.setCustomValidity("");selectedCompany=x;drawCompany(x);openTab("company")})}'
    command_run = 'function runGlobalSearch(){var q=document.getElementById("globalSearch").value;if(runTerminalCommand(q))return;var x=findCompany(q);if(!x){document.getElementById("globalSearch").setCustomValidity("No quantitative NSE stock record found. Enter a company symbol or command such as EQS, FNO or HELP.");document.getElementById("globalSearch").reportValidity();return}document.getElementById("globalSearch").setCustomValidity("");selectedCompany=x;drawCompany(x);openTab("company")}'
    command_run_lazy = 'function runGlobalSearch(){var input=document.getElementById("globalSearch");ensureTerminalModule("universe").then(function(ok){if(!ok)return;if(runTerminalCommand(input.value))return;var x=findCompany(input.value);if(!x){input.setCustomValidity("No quantitative NSE stock record found. Enter a company symbol or command such as EQS, FNO or HELP.");input.reportValidity();return}input.setCustomValidity("");selectedCompany=x;drawCompany(x);openTab("company")})}'
    if command_run in html:
        html = replace_once(html, command_run, command_run_lazy, "command-aware global search action")
    else:
        html = replace_once(html, old_run, new_run, "global search action")

    # Remove the eager all-in-one terminal fetch; modules are fetched on first use.
    html, count = re.subn(
        r'fetch\("terminal_data\.json",\{cache:"no-cache"\}\).*?\.catch\(function\(\)\{document\.getElementById\("fostatus"\)\.textContent="F&O unavailable"\}\);',
        '',
        html,
        count=1,
        flags=re.S
    )
    if count != 1:
        raise SystemExit(f"Expected to remove one eager terminal fetch, removed {count}")

    INDEX.write_text(html, encoding="utf-8")
    SOURCE.unlink()
    for name in ("quant_dashboard_data.json", "quant_history.json"):
        compact_json(OUT / name)

    print("Progressive payload build complete.")
    for path in sorted(OUT.glob("*.json")):
        print(f"PAYLOAD {path.name} {path.stat().st_size} bytes")

if __name__ == "__main__":
    main()
