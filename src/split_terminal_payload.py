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
            "fo_status": data.get("fo_status", [])
        },
        "terminal_research.json": {
            "fundamentals": data.get("fundamentals", {"status": "not_built", "companies": {}}),
            "supply_chain": data.get("supply_chain", {"coverage": {}, "data_note": "Not supplied"})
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
function ensureTerminalModule(name){
 if(terminalModuleLoaded[name])return Promise.resolve(true);
 if(terminalModulePromises[name])return terminalModulePromises[name];
 var files={universe:"terminal_universe.json",derivatives:"terminal_derivatives.json",research:"terminal_research.json"};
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
  }else if(name==="research"){R=d;if(selectedCompany&&document.getElementById("company")&&document.getElementById("company").classList.contains("active"))drawCompany(selectedCompany);}
  terminalModuleLoaded[name]=true;
  return true;
 }).catch(function(e){terminalModulePromises[name]=null;console.error("Deferred "+name+" data unavailable:",e);return false;});
 return terminalModulePromises[name];
}
'''
    html = replace_once(html, 'function openTab(id){document.querySelectorAll(".tab")', loader + '\nfunction openTab(id){document.querySelectorAll(".tab")', "tab loader insertion")
    old_open = 'function openTab(id){document.querySelectorAll(".tab").forEach(function(t){t.classList.remove("active")});var target=document.getElementById(id);if(target)target.classList.add("active");document.querySelectorAll(".side-link[data-tab]").forEach(function(b){b.classList.toggle("active",b.dataset.tab===id)});if(id==="technical")drawTech();if(id==="company"&&selectedCompany)drawCompany(selectedCompany)}'
    new_open = 'function openTab(id){document.querySelectorAll(".tab").forEach(function(t){t.classList.remove("active")});var target=document.getElementById(id);if(target)target.classList.add("active");document.querySelectorAll(".side-link[data-tab]").forEach(function(b){b.classList.toggle("active",b.dataset.tab===id)});if(id==="universe"||id==="company"||id==="ai-desk")ensureTerminalModule("universe");if(id==="fo")ensureTerminalModule("derivatives");if(id==="company"){Promise.all([ensureTerminalModule("universe"),ensureTerminalModule("research")]).then(function(results){if(results.every(Boolean)&&selectedCompany)drawCompany(selectedCompany);});}if(id==="technical")drawTech();}'
    html = replace_once(html, old_open, new_open, "openTab replacement")

    old_search = 'document.getElementById("globalSearch").addEventListener("input",function(){updateSearchSuggestions(this.value)});'
    new_search = 'document.getElementById("globalSearch").addEventListener("input",function(){var input=this;ensureTerminalModule("universe").then(function(ok){if(ok)updateSearchSuggestions(input.value)})});'
    html = replace_once(html, old_search, new_search, "global search listener")

    old_run = 'function runGlobalSearch(){var q=document.getElementById("globalSearch").value;var x=findCompany(q);if(!x){document.getElementById("globalSearch").setCustomValidity("No quantitative stock record found for this search. Try the NSE symbol.");document.getElementById("globalSearch").reportValidity();return}document.getElementById("globalSearch").setCustomValidity("");selectedCompany=x;drawCompany(x);openTab("company")}'
    new_run = 'function runGlobalSearch(){var input=document.getElementById("globalSearch");ensureTerminalModule("universe").then(function(ok){if(!ok)return;var x=findCompany(input.value);if(!x){input.setCustomValidity("No quantitative stock record found for this search. Try the NSE symbol.");input.reportValidity();return}input.setCustomValidity("");selectedCompany=x;drawCompany(x);openTab("company")})}'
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
