const marketStocks=[];
const funds=[];
const etfs=[];
const holdings=[];
const $=s=>document.querySelector(s);const $$=s=>[...document.querySelectorAll(s)];
function renderStocks(rows=marketStocks){if(!rows.length){$("#stocks-table").innerHTML='<tr><td colspan="6">No verified NSE stock records are currently loaded. Check the published market-data catalogue.</td></tr>';return;}$("#stocks-table").innerHTML=rows.map(x=>'<tr><td><div class="company-cell"><span class="stock-logo">'+x.logo+'</span><div><b>'+x.name+'</b><small>'+x.symbol+' · NSE</small></div></div></td><td><b>'+x.price+'</b></td><td class="'+(x.up?'change-up':'change-down')+'">'+x.change+'</td><td>'+x.cap+'</td><td>'+x.sector+'</td><td><button class="watch-btn" data-watch="'+x.symbol+'">＋ Watch</button></td></tr>').join("");}
function renderCards(){ if(!marketStocks.length){$("#market-movers").innerHTML='<div class="empty-state">Market movers will appear when verified NSE EOD records load.</div>';return;} $("#market-movers").innerHTML=marketStocks.slice(0,4).map(x=>'<div class="stock-card" data-symbol="'+x.symbol+'"><div class="stock-top"><span class="stock-logo">'+x.logo+'</span><span class="'+(x.up?'change-up':'change-down')+'">'+x.change+'</span></div><h3>'+x.name+'</h3><small>'+x.symbol+' · '+x.sector+'</small><div class="stock-price">'+x.price+'</div></div>').join("");}
function fundCards(rows,el){if(!rows.length){$(el).innerHTML='<div class="empty-state">No verified product records are loaded for this category.</div>';return;}$(el).innerHTML=rows.map(x=>'<div class="fund-card"><div class="fund-card-head"><span class="stock-logo">'+x.logo+'</span><div><h3>'+x.name+'</h3><small>'+x.type+'</small></div></div><div class="fund-stats"><div><small>Illustrative 3Y CAGR</small><b class="positive">'+x.return+'</b></div><div><small>Sample NAV</small><b>'+x.nav+'</b></div><div><small>Risk label</small><b>'+x.risk+'</b></div><div><small>Data status</small><b>Demo only</b></div></div><button class="outline-btn full" disabled>Details coming soon</button></div>').join("");}
function renderHoldings(){ if(!holdings.length){$("#holdings-table").innerHTML='<tr><td colspan="5">Your portfolio is empty. Add holdings only after entering your own verified transactions.</td></tr>';return;} $("#holdings-table").innerHTML=holdings.map(x=>'<tr><td><div class="company-cell"><span class="stock-logo">'+x.symbol[0]+'</span><div><b>'+x.name+'</b><small>'+x.symbol+'</small></div></div></td><td>'+x.qty+'</td><td>'+x.avg+'</td><td>'+x.last+'</td><td class="'+(x.gain.startsWith("+")?'change-up':'change-down')+'">'+x.gain+'</td></tr>').join("");}
function go(page){$$(".page").forEach(x=>x.classList.remove("active"));$("#page-"+page)?.classList.add("active");$$(".nav-item").forEach(x=>x.classList.toggle("active",x.dataset.page===page));const titles={overview:["YOUR MONEY, IN FOCUS","Good evening, investor ✦","A clearer view of the markets and your investments."],stocks:["DISCOVER","Explore stocks","Find companies listed on Indian exchanges."],funds:["INVESTMENT PRODUCTS","Mutual funds","Compare fund categories and understand risk."],etfs:["INVESTMENT PRODUCTS","ETFs, gold & silver","Track exchange-traded funds and commodity-linked instruments."],portfolio:["YOUR MONEY","My portfolio","A single view of your investments and performance."],research:["INTELLIGENCE","Research lab","Company fundamentals and quantitative research."],derivatives:["ADVANCED MARKETS","F&O studio","Explore derivatives data and strategy analytics."],assistant:["INVEST AI","Your research companion","Understand markets and companies with an AI assistant."],connectors:["PLATFORM STATUS","Integration centre","See which modules are deployed and which data connectors still need to be connected."]};let t=titles[page]||titles.overview;$("#eyebrow").textContent=t[0];$("#page-title").textContent=t[1];$("#page-subtitle").textContent=t[2];window.scrollTo({top:0,behavior:"smooth"});}
$("#navigation").addEventListener("click",e=>{const b=e.target.closest("[data-page]");if(b)go(b.dataset.page)});document.addEventListener("click",e=>{const b=e.target.closest("[data-go]");if(b)go(b.dataset.go);const stock=e.target.closest("[data-symbol]");if(stock){go("research");$("#research-company").value=stock.dataset.symbol;showCompanyCoverage(stock.dataset.symbol);}});
renderStocks();renderCards();fundCards(funds,"#fund-grid");fundCards(etfs,"#etf-grid");renderHoldings();
$("#stock-filter").addEventListener("change",e=>renderStocks(e.target.value==="all"?marketStocks:marketStocks.filter(x=>x.group===e.target.value)));
$("#dismiss-notice").onclick=()=>$(".notice").remove();$("#add-holding").onclick=()=>{go("portfolio");const status=document.querySelector("#page-portfolio .footnote");if(status)status.textContent="Sample portfolio insertion is disabled. Only add your own verified transactions.";};
function search(q){let rows=marketStocks.filter(x=>(x.name+" "+x.symbol).toLowerCase().includes(q.toLowerCase()));$("#search-results").innerHTML=rows.map(x=>'<button data-pick="'+x.symbol+'"><span><b>'+x.name+'</b><br><small>'+x.symbol+' · NSE</small></span><span>'+x.price+'</span></button>').join("")||'<div style="padding:12px;font-size:11px;color:#87948c">No matching NSE instrument in the currently loaded catalogue.</div>';$("#search-results").classList.remove("hidden");}
$("#global-search").addEventListener("input",e=>{if(e.target.value.trim())search(e.target.value.trim());else $("#search-results").classList.add("hidden")});$("#search-results").addEventListener("click",e=>{let b=e.target.closest("[data-pick]");if(b){go("research");$("#research-company").value=b.dataset.pick;showCompanyCoverage(b.dataset.pick);$("#search-results").classList.add("hidden");}});
document.addEventListener("click",e=>{if(!e.target.closest(".search-wrap"))$("#search-results").classList.add("hidden")});
$("#research-run").onclick=()=>{let q=$("#research-company").value.trim();$("#research-result").textContent=q?"Company selected: "+q+". The research interface is ready; verified filing data, valuation calculations and quant-engine outputs will populate after backend integration. No figures are fabricated.":"Enter a company name or NSE symbol.";};
$("#ask-assistant").onclick=()=>{$("#assistant-response").textContent=$("#assistant-question").value.trim()?"AI model is not connected yet. Connect a free/local model or approved provider to answer: "+$("#assistant-question").value.trim():"Type a question first.";};$$(".prompt-chips button").forEach(b=>b.onclick=()=>{$("#assistant-question").value=b.textContent;$("#assistant-question").focus()});
$$(".periods button").forEach(b=>b.onclick=()=>{$$(".periods button").forEach(x=>x.classList.remove("selected"));b.classList.add("selected")});
document.addEventListener("keydown",e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==="k"){e.preventDefault();$("#global-search").focus()}if(e.key==="Escape")$("#search-results").classList.add("hidden")});

/* Live-source catalogue bridge. All displayed market prices are NSE EOD, never tick-by-tick. */
const formatINR = value => value==null || value==="" || !Number.isFinite(Number(value)) ? "—" : "₹"+Number(value).toLocaleString("en-IN",{maximumFractionDigits:2});
const safeText = value => String(value==null?"":value).replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
let companyDirectory=[];
let companyDirectoryPromise=Promise.resolve(false);
let selectedCompanySymbol="";
let companyLoadSequence=0;
function companyTabs(active){return '<div class="company-module-tabs" style="display:flex;gap:6px;flex-wrap:wrap;margin:14px 0">'+[
 ["fundamentals","Fundamentals"],["quant","Quant"],["supply_chain","Supply chain"],["derivatives","F&O"],["annual_reports","Reports"],["news","News"]
].map(([key,label])=>'<button type="button" data-company-module="'+key+'" style="padding:7px 10px;border:1px solid var(--line);border-radius:7px;background:'+(active===key?'var(--panel)':'transparent')+';color:var(--ink);font-size:10px">'+label+'</button>').join("")+'</div>';}
function renderFundamentalsModule(payload){
 const row=payload.coverage||{},facts=Object.values(row.financial_facts||{}),available=facts.filter(x=>x.status==="AVAILABLE"),multiples=Object.entries(row.valuation||{});
 return '<div class="panel-head"><div><h3>'+safeText(row.company_name||selectedCompanySymbol)+' ('+safeText(row.symbol||selectedCompanySymbol)+')</h3><p class="muted">Filing-backed financial coverage · '+safeText(row.company_financial_status||payload.status)+'</p></div><span class="pill">'+safeText(row.financial_coverage_pct??0)+'% facts</span></div><div class="research-metrics"><div class="panel"><small>FINANCIAL INPUTS</small><b>'+available.length+'/'+facts.length+'</b><span>Reported values available</span></div><div class="panel"><small>VALUATION MULTIPLES</small><b>'+multiples.filter(([,v])=>v.value!=null).length+'/'+multiples.length+'</b><span>Calculable with verified inputs</span></div><div class="panel"><small>MARKET PRICE</small><b>'+formatINR(row.market_price)+'</b><span>'+safeText(row.price_status||"—")+'</span></div><div class="panel"><small>FILING DATE</small><b>'+safeText(row.last_filed_date||"—")+'</b><span>Source date, if supplied</span></div></div><h3>Financial statement input coverage</h3><div class="table-wrap"><table><thead><tr><th>INPUT</th><th>VALUE</th><th>STATUS</th></tr></thead><tbody>'+facts.map(x=>'<tr><td>'+safeText(x.label)+'</td><td>'+(x.value==null?"—":safeText(x.value))+'</td><td>'+safeText(x.status)+'</td></tr>').join("")+'</tbody></table></div><h3>Valuation multiples</h3><div class="table-wrap"><table><thead><tr><th>MULTIPLE</th><th>VALUE</th><th>STATUS</th><th>MISSING INPUTS</th></tr></thead><tbody>'+multiples.map(([k,v])=>'<tr><td>'+safeText(k)+'</td><td>'+(v.value==null?"—":safeText(v.value)+"x")+'</td><td>'+safeText(v.status)+'</td><td>'+safeText((v.missing_inputs||[]).join(", "))+'</td></tr>').join("")+'</tbody></table></div><p class="footnote">Missing figures are not zero. Values remain linked to their source coverage record; ratios are not invented.</p>';
}
function renderGenericCompanyModule(key,payload){
 const labels={quant:"Quantitative analysis",supply_chain:"Supply-chain evidence",derivatives:"Futures & options",annual_reports:"Annual reports",news:"Company news"};
 const status=payload.status||"UNKNOWN";
 const arrays=Object.entries(payload).filter(([,v])=>Array.isArray(v));
 let body="";
 if(key==="supply_chain"){
  const rows=payload.relationships||[],cand=payload.unverified_candidates||[];
  body='<p class="muted">'+rows.length+' verified relationships · '+cand.length+' unverified candidates. Candidate names are not confirmed counterparties.</p>';
  const all=rows.map(x=>({...x,_state:"VERIFIED"})).concat(cand.map(x=>({...x,_state:"CANDIDATE"})));
  body+='<div class="table-wrap"><table><thead><tr><th>STATUS</th><th>RELATIONSHIP</th><th>COUNTERPARTY</th><th>FY</th><th>PAGE</th><th>EVIDENCE</th></tr></thead><tbody>'+all.slice(0,100).map(x=>'<tr><td>'+safeText(x._state)+'</td><td>'+safeText(x.relationship_type)+'</td><td>'+safeText(x.counterparty)+'</td><td>'+safeText(x.fiscal_year)+'</td><td>'+safeText(x.source_page)+'</td><td>'+safeText(x.evidence_excerpt)+'</td></tr>').join("")+'</tbody></table></div>';
 }else if(key==="derivatives"){
  body='<div class="research-metrics">'+["futures","options","oi"].map(k=>'<div class="panel"><small>'+k.toUpperCase()+'</small><b>'+(payload[k]||[]).length+'</b><span>Company-matched rows</span></div>').join("")+'</div><p class="footnote">Derivative records are filtered to this issuer and retain their source date. Empty rows mean no matching published record.</p>';
 }else if(key==="annual_reports"){
  const rows=payload.documents||[];
  body='<p class="muted">'+rows.length+' indexed source documents for '+safeText(selectedCompanySymbol)+'.</p><div class="table-wrap"><table><thead><tr><th>DOCUMENT</th><th>FY</th><th>TYPE</th><th>SOURCE</th></tr></thead><tbody>'+rows.slice(0,100).map(x=>'<tr><td>'+safeText(x.source_title||x.title)+'</td><td>'+safeText(x.fiscal_year)+'</td><td>'+safeText(x.document_type||x.source_type)+'</td><td>'+(String(x.source_url||x.url||"").startsWith("http")?'<a target="_blank" rel="noopener" href="'+safeText(x.source_url||x.url)+'">Open ↗</a>':"—")+'</td></tr>').join("")+'</tbody></table></div>';
 }else if(key==="quant"){
  const obj=payload.dashboard_metrics||payload.quantitative_metrics||{};
  body='<p class="muted">Company-scoped quantitative dataset. The module remains separate from financial statements and can feed later strategy, risk and valuation analysis.</p><pre style="white-space:pre-wrap;overflow-wrap:anywhere;max-height:420px;overflow:auto;font-size:10px">'+safeText(JSON.stringify(obj,null,2))+'</pre>';
 }else if(key==="news"){
  body='<p class="muted">'+safeText(payload.note||"No source-backed news feed is published for this company yet.")+'</p>';
 }
 if(!body&&arrays.length)body=arrays.map(([k,v])=>'<p>'+safeText(k)+': '+v.length+' records</p>').join("");
 if(!body)body='<p class="muted">'+safeText(payload.note||"No company-specific records are published in this module.")+'</p>';
 return '<div class="panel-head"><div><h3>'+safeText(labels[key]||key)+'</h3><p class="muted">Isolated company data module · '+safeText(selectedCompanySymbol)+'</p></div><span class="pill">'+safeText(status)+'</span></div>'+body;
}
async function showCompanyModule(key){
 const el=$("#research-result");if(!el||!selectedCompanySymbol)return;
 if(!/^(fundamentals|quant|supply_chain|derivatives|annual_reports|news)$/.test(key))return;
 const symbol=selectedCompanySymbol;
 el.innerHTML=companyTabs(key)+'<div class="info-panel">Loading '+safeText(key.replaceAll("_"," "))+' only for '+safeText(symbol)+'…</div>';
 try{
  const response=await fetch("../company_store/companies/"+encodeURIComponent(symbol)+"/modules/"+key+".json",{cache:"no-store"});
  if(!response.ok)throw new Error("HTTP "+response.status);
  const payload=await response.json();
  if(symbol!==selectedCompanySymbol)return;
  el.innerHTML=companyTabs(key)+ (key==="fundamentals"?renderFundamentalsModule(payload):renderGenericCompanyModule(key,payload));
 }catch(error){if(symbol===selectedCompanySymbol)el.innerHTML=companyTabs(key)+'<div class="info-panel">This company module is not available in the current deployment: '+safeText(error.message)+'. Other company modules remain independent.</div>';}
}
async function showCompanyCoverage(query){
 const el=$("#research-result");if(!el)return;
 if(!companyDirectory.length)await companyDirectoryPromise;
 const q=String(query||"").trim().toUpperCase();
 const row=companyDirectory.find(x=>String(x.symbol||"").toUpperCase()===q)||companyDirectory.find(x=>String(x.company_name||"").toUpperCase().includes(q));
 if(!row){el.textContent="No exact NSE issuer match for "+query+". Try the exchange symbol or a longer company name.";return;}
 selectedCompanySymbol=row.symbol;
 const seq=++companyLoadSequence;
 el.innerHTML='<div class="panel-head"><div><h3>'+safeText(row.company_name)+' ('+safeText(row.symbol)+')</h3><p class="muted">Selected company · '+safeText(row.sector||"Sector unclassified")+' · company-isolated storage</p></div><span class="pill">SELECTED</span></div>'+companyTabs("fundamentals")+'<div class="info-panel">Loading only '+safeText(row.symbol)+' fundamentals…</div>';
 await showCompanyModule("fundamentals");
 if(seq!==companyLoadSequence)return;
}
$("#research-result").addEventListener("click",e=>{const b=e.target.closest("[data-company-module]");if(b)showCompanyModule(b.dataset.companyModule);});
fetch("../investment_catalogue.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("catalogue HTTP "+r.status);return r.json()}).then(data=>{
 const live=(data.stocks||[]).filter(x=>x.symbol);
 if(live.length){
  marketStocks.splice(0,marketStocks.length,...live.map(x=>({symbol:String(x.symbol),name:x.company_name||x.symbol,price:formatINR(x.close),change:x.day_change_pct==null?"EOD":(Number(x.day_change_pct)>=0?"+":"")+Number(x.day_change_pct).toFixed(2)+"%",up:x.day_change_pct==null?true:Number(x.day_change_pct)>=0,cap:"—",sector:x.sector||"Unclassified",group:"all",logo:String(x.symbol).slice(0,1),data_status:x.data_status||"EOD_NOT_LIVE"})));
  renderStocks();renderCards();
  const note=$(".market-status");if(note)note.innerHTML='<i></i> NSE end-of-day data · not live';
 }
 const fundsLive=data.mutual_funds||[];
 if(fundsLive.length)renderAMFIFunds(fundsLive);
 renderNSEFilings(data.nse_filings||[]);
 const status=data.sources||{};
 const noteEl=document.querySelector(".notice div span");
 if(noteEl)noteEl.textContent="NSE stock values are end-of-day archive data, not live quotes. Mutual-fund NAV comes from AMFI when available. NSE financial results are filing-discovery records; audited statement extraction is a separate step.";
 const amfiStatus=status.amfi?.status||"UNAVAILABLE";
 const fundHeading=document.querySelector("#page-funds .section-heading p");
 if(fundHeading)fundHeading.textContent="AMFI NAV source: "+amfiStatus+" · "+(status.amfi?.records||0)+" schemes";
}).catch(err=>{console.warn("Investment catalogue unavailable:",err);});
companyDirectoryPromise=fetch("../company_store/index.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("company index HTTP "+r.status);return r.json()}).then(data=>{companyDirectory=data.companies||[];return true;}).catch(err=>{console.warn("Company directory unavailable:",err);return false;});
$("#research-run").onclick=()=>{const q=$("#research-company").value.trim();if(!q){$("#research-result").textContent="Enter a company name or NSE symbol.";return;}if(companyDirectory.length)showCompanyCoverage(q);else $("#research-result").textContent="Company directory is not available in this deployment yet.";};


/* Integration Centre: build scaffolds are available; external sources remain independently gated. */
function renderIntegrationStatus(report){
 const grid=$("#connector-status-grid"), summary=$("#connector-status-summary");
 if(!grid||!summary)return;
 const modules=Array.isArray(report.modules)?report.modules:[];
 const counts={ready:0,pending:0,other:0};
 modules.forEach(x=>{
   const st=String(x.status||"PENDING").toUpperCase();
   if(["CONNECTED","AVAILABLE","CALCULATED","READY"].includes(st))counts.ready++;
   else if(st.includes("PENDING")||st.includes("REQUIRED")||st.includes("UNAVAILABLE")||st.includes("PARTIAL")||st.includes("CLASSIFICATION"))counts.pending++;
   else counts.other++;
 });
 summary.innerHTML='<div class="connector-summary-item"><small>MODULES</small><b>'+modules.length+'</b></div><div class="connector-summary-item"><small>CONNECTED / READY</small><b>'+counts.ready+'</b></div><div class="connector-summary-item"><small>AWAITING INPUTS</small><b>'+counts.pending+'</b></div><div class="connector-summary-item"><small>ISSUER DIRECTORY</small><b>'+Number(report.coverage?.business_dna_issuer_nodes||0).toLocaleString("en-IN")+'</b></div>';
 grid.innerHTML=modules.map(item=>{
   const status=String(item.status||"PENDING").toUpperCase();
   const ready=["CONNECTED","AVAILABLE","CALCULATED","READY"].includes(status);
   const tone=ready?"connector-ready":"connector-pending";
   const metrics=Object.entries(item.metrics||{}).map(([k,v])=>'<span><small>'+safeText(k.replaceAll("_"," "))+'</small><b>'+safeText(v)+'</b></span>').join("");
   return '<article class="panel connector-card"><div class="connector-card-top"><span class="connector-id">'+safeText(item.id||"module")+'</span><span class="connector-status '+tone+'">'+safeText(status.replaceAll("_"," "))+'</span></div><h3>'+safeText(item.name||"Unnamed module")+'</h3><p>'+safeText(item.detail||"No status detail supplied.")+'</p><div class="connector-metrics">'+metrics+'</div><div class="connector-next"><small>NEXT CONNECTION STEP</small><span>'+safeText(item.next_step||"Awaiting connector configuration.")+'</span></div></article>';
 }).join("")||'<div class="panel info-panel">No integration modules were published in the status file.</div>';
 const stamp=$("#connector-generated-at");
 if(stamp)stamp.textContent=report.generated_utc||"Timestamp unavailable";
}
fetch("../integration_status.json",{cache:"no-store"})
 .then(r=>{if(!r.ok)throw new Error("integration status HTTP "+r.status);return r.json();})
 .then(renderIntegrationStatus)
 .catch(err=>{const grid=$("#connector-status-grid");if(grid)grid.textContent="Integration status is not available in this deployment yet. No connector has been assumed ready.";console.warn("Integration status unavailable:",err);});
