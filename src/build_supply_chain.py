import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlparse
import pandas as pd
import requests
from html.parser import HTMLParser

BASE = Path("data/supply_chain")
REL_COLUMNS = ["company_symbol","counterparty","relationship_type","segment","product_or_service","geography","value","value_currency","share_pct","fiscal_year","source_url","source_title","source_page","evidence_excerpt","confidence","disclosure_status"]
METRIC_COLUMNS = ["company_symbol","fiscal_year","purchases_from_trading_houses_pct","trading_house_count","top10_purchase_concentration_pct","sales_to_dealers_pct","dealer_count","top10_sales_concentration_pct","related_party_purchase_pct","related_party_sales_pct","source_url","source_title"]
SOURCE_COLUMNS = ["company_symbol","source_type","source_url","source_title","fiscal_year"]
CANDIDATE_COLUMNS = ["company_symbol","company_name","counterparty","relationship_type","segment","product_or_service","geography","value","value_currency","share_pct","fiscal_year","source_url","source_title","source_page","evidence_excerpt","confidence","disclosure_status"]
EVIDENCE_COLUMNS = ["company_symbol","company_name","document_url","document_title","page_number","evidence_type","relationship_type_hint","evidence_excerpt","review_status"]

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","noscript"): self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript") and self.skip: self.skip -= 1
    def handle_data(self, data):
        if not self.skip and data.strip(): self.parts.append(data.strip())

def read_csv(path, columns):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(columns=columns).to_csv(path,index=False)
    try:
        frame = pd.read_csv(path).fillna("")
        # Older CSVs may predate newer provenance fields; add them without
        # discarding any existing columns or rows.
        for column in columns:
            if column not in frame.columns:
                frame[column] = ""
        return frame
    except Exception:
        return pd.DataFrame(columns=columns)

def collect_source_metadata(sources):
    records=[]
    for _, row in sources.iterrows():
        url=str(row.get("source_url","")).strip()
        if not url.startswith(("http://","https://")): continue
        status="registered; not parsed"
        title=str(row.get("source_title","")).strip()
        try:
            response=requests.get(url,headers={"User-Agent":"Mozilla/5.0 NSE-Investment-Intelligence research bot contact: public-disclosure-only"},timeout=12)
            status="reachable" if response.ok else "HTTP "+str(response.status_code)
            if response.ok and "text/html" in response.headers.get("content-type","").lower() and not title:
                parser=TextParser(); parser.feed(response.text[:500000])
                title=(parser.parts[0][:180] if parser.parts else urlparse(url).netloc)
        except requests.RequestException as exc: status="fetch error: "+str(exc)[:160]
        records.append({"company_symbol":row.get("company_symbol",""),"source_type":row.get("source_type",""),"source_url":url,"source_title":title,"fiscal_year":row.get("fiscal_year",""),"source_status":status})
    return records

def is_verified_relationship(row):
    """Only publish reviewed relationships with traceable page-level evidence."""
    status = str(row.get("disclosure_status", "")).strip().lower()
    url = str(row.get("source_url", "")).strip()
    excerpt = str(row.get("evidence_excerpt", "")).strip()
    page = row.get("source_page", "")
    try:
        page_number = float(page)
        valid_page = page_number >= 1 and page_number.is_integer()
    except (TypeError, ValueError):
        valid_page = False
    return status in {"verified", "verified_disclosed", "manually_verified", "reviewed_verified"} and url.startswith(("https://", "http://")) and bool(excerpt) and valid_page

def build(output_dir):
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    BASE.mkdir(parents=True,exist_ok=True)
    rel=read_csv(BASE/"relationships.csv",REL_COLUMNS)
    metrics=read_csv(BASE/"disclosure_metrics.csv",METRIC_COLUMNS)
    sources=read_csv(BASE/"company_sources.csv",SOURCE_COLUMNS)
    # Discovery writes issuer report URLs to discovered_sources.csv. Merge those
    # records into the source register; previously this builder read only the
    # manual company_sources.csv and silently discarded all discovered URLs.
    discovered=read_csv(BASE/"discovered_sources.csv",SOURCE_COLUMNS)
    if not discovered.empty:
        sources=pd.concat([sources,discovered],ignore_index=True)
        sources=sources.drop_duplicates(["company_symbol","source_url"],keep="last")
    candidates=read_csv(BASE/"relationships_candidates.csv",CANDIDATE_COLUMNS)
    evidence=read_csv(BASE/"disclosure_evidence.csv",EVIDENCE_COLUMNS)
    # Keep only evidence-backed named counterparties. No inferred names are fabricated.
    if not rel.empty:
        rel["relationship_type"]=rel["relationship_type"].astype(str).str.lower()
        rel=rel[rel["relationship_type"].isin(["supplier","customer","buyer","distributor","logistics","technology","other"])]
        rel=rel[rel["counterparty"].astype(str).str.strip().ne("")]
        rel=rel[rel.apply(is_verified_relationship, axis=1)]
    rel_records=rel.replace({float("nan"):None}).to_dict("records")
    metric_records=metrics.replace({float("nan"):None}).to_dict("records")
    source_records=collect_source_metadata(sources)
    candidate_records=candidates.replace({float("nan"):None}).to_dict("records")
    evidence_records=evidence.replace({float("nan"):None}).to_dict("records")
    # Business DNA graph: verified edges only; extracted candidates stay separate.
    nodes={}
    edges=[]
    # Seed the issuer side from the complete active NSE cash-equity universe.
    # This gives every eligible listed company a Business DNA profile node,
    # even when the current disclosure dataset contains no verified edges.
    universe_path=out/"market_universe.csv"
    listed_companies=0
    if universe_path.exists():
        universe=pd.read_csv(universe_path,low_memory=False).fillna("")
        required={"symbol","instrument_type","asset_class","series"}
        if required.issubset(universe.columns):
            eligible=universe[
                universe["instrument_type"].astype(str).str.upper().eq("CASH")
                & universe["asset_class"].astype(str).str.upper().eq("EQUITY")
                & universe["series"].astype(str).str.upper().isin({"EQ","SM","ST","BE","BZ","E1","E2"})
            ].copy()
            eligible["symbol"]=eligible["symbol"].astype(str).str.strip().str.upper()
            eligible=eligible[eligible["symbol"].ne("") & eligible["symbol"].ne("NAN")]
            eligible=eligible.sort_values(["security_name","symbol"] if "security_name" in eligible.columns else ["symbol"])
            eligible=eligible.drop_duplicates("symbol",keep="first")
            for company in eligible.to_dict("records"):
                symbol=str(company["symbol"])
                issuer_id="nse:"+symbol
                nodes.setdefault(issuer_id,{
                    "id":issuer_id,
                    "label":str(company.get("security_name") or symbol).strip() or symbol,
                    "symbol":symbol,
                    "entity_type":"listed_company",
                    "exchange":"NSE",
                    "isin":str(company.get("isin","")),
                    "series":str(company.get("series","")),
                    "verified_relationship_count":0,
                    "relationship_status":"NO_VERIFIED_DISCLOSURE_FOUND"
                })
            listed_companies=len(eligible)
    for item in rel_records:
        issuer=str(item.get("company_symbol","")).strip().upper()
        counterparty=str(item.get("counterparty","")).strip()
        if not issuer or not counterparty:
            continue
        issuer_id="nse:"+issuer
        counterparty_id="entity:"+re.sub(r"[^a-z0-9]+","-",counterparty.lower()).strip("-")
        nodes.setdefault(issuer_id,{"id":issuer_id,"label":issuer,"entity_type":"listed_company","exchange":"NSE"})
        nodes.setdefault(counterparty_id,{"id":counterparty_id,"label":counterparty,"entity_type":"disclosed_counterparty"})
        edges.append({
            "id":f"{issuer_id}|{str(item.get('relationship_type','')).lower()}|{counterparty_id}|{item.get('fiscal_year','')}",
            "from":issuer_id,"to":counterparty_id,
            "relationship_type":str(item.get("relationship_type","")).lower(),
            "segment":item.get("segment",""),"product_or_service":item.get("product_or_service",""),
            "geography":item.get("geography",""),"value":item.get("value",""),
            "value_currency":item.get("value_currency",""),"share_pct":item.get("share_pct",""),
            "fiscal_year":item.get("fiscal_year",""),"source_url":item.get("source_url",""),
            "source_title":item.get("source_title",""),"source_page":int(float(item.get("source_page") or 0)),
            "evidence_excerpt":item.get("evidence_excerpt",""),
            "confidence":item.get("confidence",""),"verification_status":"verified_disclosed",
            "disclosure_type":"public_company_disclosure"
        })
    relationship_counts={}
    for edge in edges:
        relationship_counts[edge["from"]]=relationship_counts.get(edge["from"],0)+1
    for issuer_id,node in nodes.items():
        if node.get("entity_type")!="listed_company":
            continue
        count=relationship_counts.get(issuer_id,0)
        node["verified_relationship_count"]=count
        node["relationship_status"]="VERIFIED_RELATIONSHIPS_AVAILABLE" if count else "NO_VERIFIED_DISCLOSURE_FOUND"
    listed_issuer_ids={node_id for node_id,node in nodes.items() if node.get("entity_type")=="listed_company"}
    companies_with_edges={edge["from"] for edge in edges if edge["from"] in listed_issuer_ids}
    listed_companies=len(listed_issuer_ids)
    companies_without_edges=max(0,listed_companies-len(companies_with_edges))
    business_dna={
        "schema_version":"1.0","nodes":list(nodes.values()),"edges":edges,
        "unverified_candidates":candidate_records,
        "coverage":{
            "listed_companies":listed_companies,
            "companies_with_verified_edges":len(companies_with_edges),
            "companies_without_verified_edges":companies_without_edges,
            "relationship_coverage_pct":round(100*len(companies_with_edges)/listed_companies,2) if listed_companies else 0,
            "verified_edges":len(edges),
            "counterparties":sum(1 for n in nodes.values() if n["entity_type"]=="disclosed_counterparty"),
            "unverified_candidates":len(candidate_records)
        },
        "verification_policy":"Only reviewed relationships with an HTTP(S) source, non-empty evidence excerpt and valid page number enter verified edges. Extracted candidates remain unverified.",
        "generated_from":"supply_chain_data"
    }
    payload={"relationships":rel_records,"candidates":candidate_records,
             "evidence":evidence_records,"business_dna":business_dna,
             "disclosures":metric_records,"sources":source_records,
             "coverage":{"named_relationships":len(rel_records),"companies_with_named_relationships":int(rel["company_symbol"].nunique()) if not rel.empty else 0,
                         "companies_with_disclosure_metrics":int(metrics["company_symbol"].nunique()) if not metrics.empty else 0,
                         "registered_sources":len(source_records),
                         "candidate_relationships":len(candidates),
                         "evidence_pages":len(evidence)},
             "data_note":"Named counterparties appear only where a source explicitly identifies them. Aggregate BRSR concentration disclosures are not converted into invented supplier/customer names. Coverage is incomplete and varies by company."}
    (out/"supply_chain_data.json").write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    (out/"business_dna_graph.json").write_text(
        json.dumps(business_dna,ensure_ascii=False,allow_nan=False,separators=(",",":")),
        encoding="utf-8")
    html = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Supply Chain Intelligence</title><style>
body{margin:0;background:#080d18;color:#edf4ff;font:13px Arial}header{padding:20px 24px;background:#101b2c;border-bottom:1px solid #293951}main{max-width:1700px;margin:auto;padding:18px}.panel,.kpi{background:#111b2c;border:1px solid #293951;border-radius:10px;padding:15px;margin-bottom:12px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.big{font-size:23px;font-weight:bold;margin-top:7px}.muted{color:#9aabc2;font-size:11px;line-height:1.6}input,select,button{padding:10px;background:#17283e;color:#edf4ff;border:1px solid #38516f;border-radius:6px;margin:3px}table{border-collapse:collapse;width:100%;font-size:11px}td,th{text-align:left;padding:9px;border-bottom:1px solid #293951;white-space:nowrap}th{background:#19283e;position:sticky;top:0}.tablebox{overflow:auto;max-height:500px}.flow{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:12px 0}.node{border:1px solid #47617f;background:#14243a;border-radius:8px;padding:12px;min-width:150px}.arrow{font-size:22px;color:#9aabc2}@media(max-width:800px){.grid{grid-template-columns:1fr 1fr}}</style></head><body>
<header><h2>COMPANY SUPPLY-CHAIN INTELLIGENCE</h2><div class="muted">Supplier • manufacturer/service provider • customer ecosystem | Evidence-led disclosures</div><p><a href="index.html" style="color:#9bc7ff">← Back to NSE terminal</a></p></header>
<main><div class="grid"><div class="kpi">Named relationships<div class="big" id="nrel">—</div></div><div class="kpi">Companies covered<div class="big" id="nco">—</div></div><div class="kpi">Disclosure metrics<div class="big" id="nmet">—</div></div><div class="kpi">Sources checked<div class="big" id="nsrc">—</div></div></div>
<div class="panel"><b>Search company ecosystem</b><p class="muted">Search any NSE symbol. The graph and tables show only relationships backed by a cited public disclosure or registered source.</p><input id="q" placeholder="Company symbol or counterparty"><select id="type"><option value="">All relationship types</option><option>supplier</option><option>customer</option><option>buyer</option><option>distributor</option><option>logistics</option><option>technology</option></select><button id="clear">Clear</button><div id="flow" class="flow"></div><div class="tablebox"><table><thead><tr><th>Listed company</th><th>Relationship</th><th>Counterparty</th><th>Segment / input</th><th>Geography</th><th>Value</th><th>Share %</th><th>FY</th><th>Confidence</th><th>Evidence</th></tr></thead><tbody id="rows"></tbody></table></div><p id="note" class="muted"></p></div>
<div class="panel"><b>Business DNA issuer directory</b><p class="muted">All eligible NSE cash-equity issuers are listed below. A company with no verified edge is still present; it means no named relationship has yet been verified in the collected disclosures, not that the company has no suppliers or customers. Search the symbol or name above to narrow this directory.</p><div class="tablebox"><table><thead><tr><th>Symbol</th><th>Company</th><th>Verified relationships</th><th>Current coverage status</th></tr></thead><tbody id="companyDirectory"></tbody></table></div><p class="muted" id="directoryNote"></p></div>
<div class="panel"><b>Automated disclosure candidates — review before treating as confirmed</b><p class="muted">These names were extracted from tables in discovered reports. They are unverified candidates, not confirmed commercial relationships. Open the cited report and page before relying on them.</p><div class="tablebox"><table><thead><tr><th>Company</th><th>Candidate counterparty</th><th>Relationship hint</th><th>FY</th><th>Page</th><th>Confidence</th><th>Evidence</th><th>Source</th></tr></thead><tbody id="candidates"></tbody></table></div></div>
<div class="panel"><b>Supplier and customer concentration</b><p class="muted">BRSR metrics may disclose aggregate trading-house and dealer concentration without naming counterparties. These metrics are useful for dependency analysis but do not reveal identities.</p><div class="tablebox"><table><thead><tr><th>Company</th><th>FY</th><th>Trading-house purchase %</th><th>Trading houses</th><th>Top 10 purchase %</th><th>Dealer sales %</th><th>Dealers</th><th>Top 10 sales %</th><th>RPT purchase %</th><th>RPT sales %</th><th>Source</th></tr></thead><tbody id="metrics"></tbody></table></div></div>
<div class="panel"><b>Source register</b><div class="tablebox"><table><thead><tr><th>Company</th><th>Source type</th><th>Document / page</th><th>Fiscal year</th><th>Fetch status</th><th>URL</th></tr></thead><tbody id="sources"></tbody></table></div></div>
<p class="muted" id="disclaimer"></p></main><script>
let D={};function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function render(){let q=document.getElementById("q").value.toLowerCase(),t=document.getElementById("type").value;let a=(D.relationships||[]).filter(x=>(!q||(String(x.company_symbol)+" "+String(x.counterparty)).toLowerCase().includes(q))&&(!t||String(x.relationship_type).toLowerCase()===t));document.getElementById("rows").innerHTML=a.map(x=>"<tr><td>"+esc(x.company_symbol)+"</td><td>"+esc(x.relationship_type)+"</td><td>"+esc(x.counterparty)+"</td><td>"+esc(x.segment||x.product_or_service)+"</td><td>"+esc(x.geography)+"</td><td>"+esc(x.value)+" "+esc(x.value_currency)+"</td><td>"+esc(x.share_pct)+"</td><td>"+esc(x.fiscal_year)+"</td><td>"+esc(x.confidence||x.disclosure_status)+"</td><td>"+(x.source_url?"<a target='_blank' rel='noopener' href='"+esc(x.source_url)+"'>Open source</a>":"Not linked")+"</td></tr>").join("");let edges=(D.business_dna&&D.business_dna.edges)||[];let graphRows=edges.filter(x=>(!q||(String(x.from)+" "+String(x.to)+" "+String(x.relationship_type)).toLowerCase().includes(q)||String((D.business_dna.nodes||[]).find(n=>n.id===x.to)?.label||"").toLowerCase().includes(q))&&(!t||x.relationship_type===t));document.getElementById("flow").innerHTML=graphRows.slice(0,40).map(x=>{let n=(D.business_dna.nodes||[]).find(v=>v.id===x.to)||{};return "<div class='node'><b>"+esc(x.from.replace("nse:",""))+"</b><div class='muted'>"+esc(x.relationship_type)+" → "+esc(n.label||x.to)+"</div><div class='muted'>FY "+esc(x.fiscal_year)+" · p."+esc(x.source_page)+"</div>"+(x.source_url?"<a target='_blank' rel='noopener' href='"+esc(x.source_url)+"'>Evidence ↗</a>":"")+"</div>";}).join("")||"<div class='muted'>No verified graph edges match this search. Unverified candidates are listed separately below.</div>";document.getElementById("note").textContent=a.length+" evidence-backed relationships shown. Graph: "+graphRows.length+" verified edges. No record does not mean the company has no suppliers or customers.";let issuers=(D.business_dna&&D.business_dna.nodes||[]).filter(x=>x.entity_type==="listed_company").filter(x=>!q||(String(x.symbol||x.label).toLowerCase().includes(q)||String(x.label).toLowerCase().includes(q)));document.getElementById("companyDirectory").innerHTML=issuers.slice(0,250).map(x=>"<tr><td>"+esc(x.symbol||x.label)+"</td><td>"+esc(x.label)+"</td><td>"+esc(x.verified_relationship_count||0)+"</td><td>"+esc(x.relationship_status||"NO_VERIFIED_DISCLOSURE_FOUND")+"</td></tr>").join("")||"<tr><td colspan='4'>No listed company matches this search.</td></tr>";document.getElementById("directoryNote").textContent="Showing "+Math.min(250,issuers.length)+" of "+issuers.length+" matching NSE issuers. Use search to narrow the full directory."}
fetch("supply_chain_data.json").then(r=>r.json()).then(d=>{D=d;document.getElementById("nrel").textContent=d.coverage.named_relationships;document.getElementById("nco").textContent=d.coverage.companies_with_named_relationships;document.getElementById("nmet").textContent=d.disclosures.length;document.getElementById("nsrc").textContent=d.coverage.registered_sources;render();if(!d.coverage.registered_sources&&!d.coverage.named_relationships&&!d.coverage.evidence_pages){document.getElementById("note").textContent="No issuer reports or relationship evidence were discovered in the latest run. Empty search results are retried daily; do not treat this as proof that a company has no suppliers or customers.";}document.getElementById("candidates").innerHTML=(d.candidates||[]).map(x=>"<tr><td>"+esc(x.company_symbol)+"</td><td>"+esc(x.counterparty)+"</td><td>"+esc(x.relationship_type)+"</td><td>"+esc(x.fiscal_year)+"</td><td>"+esc(x.source_page)+"</td><td>"+esc(x.confidence)+"</td><td>"+esc(x.evidence_excerpt)+"</td><td>"+(x.source_url?"<a target='_blank' rel='noopener' href='"+esc(x.source_url)+"'>Open report</a>":"—")+"</td></tr>").join("");document.getElementById("metrics").innerHTML=d.disclosures.map(x=>"<tr><td>"+esc(x.company_symbol)+"</td><td>"+esc(x.fiscal_year)+"</td><td>"+esc(x.purchases_from_trading_houses_pct)+"</td><td>"+esc(x.trading_house_count)+"</td><td>"+esc(x.top10_purchase_concentration_pct)+"</td><td>"+esc(x.sales_to_dealers_pct)+"</td><td>"+esc(x.dealer_count)+"</td><td>"+esc(x.top10_sales_concentration_pct)+"</td><td>"+esc(x.related_party_purchase_pct)+"</td><td>"+esc(x.related_party_sales_pct)+"</td><td>"+(x.source_url?"<a target='_blank' rel='noopener' href='"+esc(x.source_url)+"'>Open</a>":"—")+"</td></tr>").join("");document.getElementById("sources").innerHTML=d.sources.map(x=>"<tr><td>"+esc(x.company_symbol)+"</td><td>"+esc(x.source_type)+"</td><td>"+esc(x.source_title)+"</td><td>"+esc(x.fiscal_year)+"</td><td>"+esc(x.source_status)+"</td><td><a target='_blank' rel='noopener' href='"+esc(x.source_url)+"'>Open</a></td></tr>").join("");document.getElementById("disclaimer").textContent=d.data_note}).catch(e=>document.getElementById("note").textContent="Data loading error: "+e.message);
document.getElementById("q").oninput=render;document.getElementById("type").onchange=render;document.getElementById("clear").onclick=()=>{document.getElementById("q").value="";document.getElementById("type").value="";render()};
</script></body></html>"""
    (out/"supply_chain.html").write_text(html,encoding="utf-8")
    print("Supply-chain intelligence page generated; named relationships:",len(rel_records),"disclosure metrics:",len(metric_records),"registered sources:",len(source_records))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output-dir",default="output");a=p.parse_args();build(a.output_dir)
