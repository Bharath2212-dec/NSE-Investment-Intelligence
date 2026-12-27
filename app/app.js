const demoStocks=[
{symbol:"RELIANCE",name:"Reliance Industries",price:"₹1,548.20",change:"+1.24%",up:true,cap:"₹20.9L Cr",sector:"Energy",group:"energy",logo:"R"},
{symbol:"HDFCBANK",name:"HDFC Bank",price:"₹1,012.45",change:"+0.82%",up:true,cap:"₹7.7L Cr",sector:"Banking",group:"banking",logo:"H"},
{symbol:"ICICIBANK",name:"ICICI Bank",price:"₹1,386.70",change:"+0.56%",up:true,cap:"₹9.8L Cr",sector:"Banking",group:"banking",logo:"I"},
{symbol:"INFY",name:"Infosys",price:"₹1,642.10",change:"−0.38%",up:false,cap:"₹6.8L Cr",sector:"Technology",group:"technology",logo:"i"},
{symbol:"TCS",name:"Tata Consultancy Services",price:"₹3,892.00",change:"+0.31%",up:true,cap:"₹14.1L Cr",sector:"Technology",group:"technology",logo:"T"},
{symbol:"SUNPHARMA",name:"Sun Pharmaceutical",price:"₹1,724.50",change:"+1.08%",up:true,cap:"₹4.1L Cr",sector:"Pharma",group:"pharma",logo:"S"},
{symbol:"LT",name:"Larsen & Toubro",price:"₹3,680.25",change:"−0.22%",up:false,cap:"₹5.1L Cr",sector:"Industrials",group:"industrials",logo:"L"},
{symbol:"TATAMOTORS",name:"Tata Motors",price:"₹684.60",change:"+0.74%",up:true,cap:"₹2.5L Cr",sector:"Auto",group:"auto",logo:"T"}
];
const funds=[{name:"Nifty 50 Index Fund",type:"Index · Direct Growth",return:"14.8%",risk:"Very high",nav:"₹248.62",logo:"N"},{name:"Nifty Next 50 Index",type:"Index · Direct Growth",return:"18.2%",risk:"Very high",nav:"₹62.84",logo:"N"},{name:"Parag Parikh Flexi Cap",type:"Flexi cap · Direct Growth",return:"17.1%",risk:"Very high",nav:"₹82.16",logo:"P"},{name:"HDFC Balanced Advantage",type:"Hybrid · Direct Growth",return:"12.4%",risk:"High",nav:"₹521.40",logo:"H"},{name:"SBI Small Cap Fund",type:"Small cap · Direct Growth",return:"21.6%",risk:"Very high",nav:"₹186.75",logo:"S"},{name:"ICICI Prudential Short Term",type:"Debt · Direct Growth",return:"7.3%",risk:"Moderate",nav:"₹58.91",logo:"I"}];
const etfs=[{name:"Nippon India ETF Nifty 50",type:"Nifty 50 · Equity ETF",return:"14.2%",risk:"High",nav:"₹262.40",logo:"N"},{name:"Gold BeES",type:"Gold ETF",return:"19.4%",risk:"Moderate",nav:"₹74.82",logo:"Au"},{name:"Silver BeES",type:"Silver ETF",return:"22.8%",risk:"High",nav:"₹91.65",logo:"Ag"},{name:"Nifty Bank ETF",type:"Banking index ETF",return:"11.6%",risk:"High",nav:"₹532.10",logo:"B"}];
const holdings=[{name:"HDFC Bank",symbol:"HDFCBANK",qty:40,avg:"₹965.20",last:"₹1,012.45",gain:"+4.9%"},{name:"Reliance Industries",symbol:"RELIANCE",qty:25,avg:"₹1,490.00",last:"₹1,548.20",gain:"+3.9%"},{name:"Infosys",symbol:"INFY",qty:30,avg:"₹1,680.00",last:"₹1,642.10",gain:"−2.3%"}];
const $=s=>document.querySelector(s);const $$=s=>[...document.querySelectorAll(s)];
function renderStocks(rows=demoStocks){$("#stocks-table").innerHTML=rows.map(x=>'<tr><td><div class="company-cell"><span class="stock-logo">'+x.logo+'</span><div><b>'+x.name+'</b><small>'+x.symbol+' · NSE</small></div></div></td><td><b>'+x.price+'</b></td><td class="'+(x.up?'change-up':'change-down')+'">'+x.change+'</td><td>'+x.cap+'</td><td>'+x.sector+'</td><td><button class="watch-btn" data-watch="'+x.symbol+'">＋ Watch</button></td></tr>').join("");}
function renderCards(){ $("#market-movers").innerHTML=demoStocks.slice(0,4).map(x=>'<div class="stock-card" data-symbol="'+x.symbol+'"><div class="stock-top"><span class="stock-logo">'+x.logo+'</span><span class="'+(x.up?'change-up':'change-down')+'">'+x.change+'</span></div><h3>'+x.name+'</h3><small>'+x.symbol+' · '+x.sector+'</small><div class="stock-price">'+x.price+'</div></div>').join("");}
function fundCards(rows,el){$(el).innerHTML=rows.map(x=>'<div class="fund-card"><div class="fund-card-head"><span class="stock-logo">'+x.logo+'</span><div><h3>'+x.name+'</h3><small>'+x.type+'</small></div></div><div class="fund-stats"><div><small>Illustrative 3Y CAGR</small><b class="positive">'+x.return+'</b></div><div><small>Sample NAV</small><b>'+x.nav+'</b></div><div><small>Risk label</small><b>'+x.risk+'</b></div><div><small>Data status</small><b>Demo only</b></div></div><button class="outline-btn full" disabled>Details coming soon</button></div>').join("");}
function renderHoldings(){ $("#holdings-table").innerHTML=holdings.map(x=>'<tr><td><div class="company-cell"><span class="stock-logo">'+x.symbol[0]+'</span><div><b>'+x.name+'</b><small>'+x.symbol+'</small></div></div></td><td>'+x.qty+'</td><td>'+x.avg+'</td><td>'+x.last+'</td><td class="'+(x.gain.startsWith("+")?'change-up':'change-down')+'">'+x.gain+'</td></tr>').join("");}
function go(page){$$(".page").forEach(x=>x.classList.remove("active"));$("#page-"+page)?.classList.add("active");$$(".nav-item").forEach(x=>x.classList.toggle("active",x.dataset.page===page));const titles={overview:["YOUR MONEY, IN FOCUS","Good evening, investor ✦","A clearer view of the markets and your investments."],stocks:["DISCOVER","Explore stocks","Find companies listed on Indian exchanges."],funds:["INVESTMENT PRODUCTS","Mutual funds","Compare fund categories and understand risk."],etfs:["INVESTMENT PRODUCTS","ETFs, gold & silver","Track exchange-traded funds and commodity-linked instruments."],portfolio:["YOUR MONEY","My portfolio","A single view of your investments and performance."],research:["INTELLIGENCE","Research lab","Company fundamentals and quantitative research."],derivatives:["ADVANCED MARKETS","F&O studio","Explore derivatives data and strategy analytics."],assistant:["INVEST AI","Your research companion","Understand markets and companies with an AI assistant."],connectors:["PLATFORM STATUS","Integration centre","See which modules are deployed and which data connectors still need to be connected."]};let t=titles[page]||titles.overview;$("#eyebrow").textContent=t[0];$("#page-title").textContent=t[1];$("#page-subtitle").textContent=t[2];window.scrollTo({top:0,behavior:"smooth"});}
$("#navigation").addEventListener("click",e=>{const b=e.target.closest("[data-page]");if(b)go(b.dataset.page)});document.addEventListener("click",e=>{const b=e.target.closest("[data-go]");if(b)go(b.dataset.go);const stock=e.target.closest("[data-symbol]");if(stock){go("research");$("#research-company").value=stock.dataset.symbol;$("#research-result").textContent="Selected "+stock.dataset.symbol+". Live company payload connection is the next integration step.";}});
renderStocks();renderCards();fundCards(funds,"#fund-grid");fundCards(etfs,"#etf-grid");renderHoldings();
$("#stock-filter").addEventListener("change",e=>renderStocks(e.target.value==="all"?demoStocks:demoStocks.filter(x=>x.group===e.target.value)));
$("#dismiss-notice").onclick=()=>$(".notice").remove();$("#add-holding").onclick=()=>{if(!holdings.some(x=>x.symbol==="ICICIBANK"))holdings.push({name:"ICICI Bank",symbol:"ICICIBANK",qty:10,avg:"₹1,350.00",last:"₹1,386.70",gain:"+2.7%"});renderHoldings();$("#add-holding").textContent="Sample holding added";};
function search(q){let rows=demoStocks.filter(x=>(x.name+" "+x.symbol).toLowerCase().includes(q.toLowerCase()));$("#search-results").innerHTML=rows.map(x=>'<button data-pick="'+x.symbol+'"><span><b>'+x.name+'</b><br><small>'+x.symbol+' · NSE</small></span><span>'+x.price+'</span></button>').join("")||'<div style="padding:12px;font-size:11px;color:#87948c">No sample match. Connect full exchange universe for wider search.</div>';$("#search-results").classList.remove("hidden");}
$("#global-search").addEventListener("input",e=>{if(e.target.value.trim())search(e.target.value.trim());else $("#search-results").classList.add("hidden")});$("#search-results").addEventListener("click",e=>{let b=e.target.closest("[data-pick]");if(b){go("research");$("#research-company").value=b.dataset.pick;$("#research-result").textContent="Selected "+b.dataset.pick+". Awaiting verified company fundamentals and quant payload.";$("#search-results").classList.add("hidden");}});
document.addEventListener("click",e=>{if(!e.target.closest(".search-wrap"))$("#search-results").classList.add("hidden")});
$("#research-run").onclick=()=>{let q=$("#research-company").value.trim();$("#research-result").textContent=q?"Company selected: "+q+". The research interface is ready; verified filing data, valuation calculations and quant-engine outputs will populate after backend integration. No figures are fabricated.":"Enter a company name or NSE symbol.";};
$("#ask-assistant").onclick=()=>{$("#assistant-response").textContent=$("#assistant-question").value.trim()?"AI model is not connected yet. Connect a free/local model or approved provider to answer: "+$("#assistant-question").value.trim():"Type a question first.";};$$(".prompt-chips button").forEach(b=>b.onclick=()=>{$("#assistant-question").value=b.textContent;$("#assistant-question").focus()});
$$(".periods button").forEach(b=>b.onclick=()=>{$$(".periods button").forEach(x=>x.classList.remove("selected"));b.classList.add("selected")});
document.addEventListener("keydown",e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==="k"){e.preventDefault();$("#global-search").focus()}if(e.key==="Escape")$("#search-results").classList.add("hidden")});

/* Live-source catalogue bridge. All displayed market prices are NSE EOD, never tick-by-tick. */
const formatINR = value => value==null || value==="" || !Number.isFinite(Number(value)) ? "—" : "₹"+Number(value).toLocaleString("en-IN",{maximumFractionDigits:2});
const safeText = value => String(value==null?"":value).replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
let coverageRows=[];
function renderAMFIFunds(rows){
 const el=$("#fund-grid"); if(!el||!rows.length)return;
 const list=rows.slice(0,60);
 el.innerHTML=list.map(x=>'<div class="fund-card"><div class="fund-card-head"><span class="stock-logo">MF</span><div><h3>'+safeText(x.scheme_name)+'</h3><small>'+safeText(x.fund_house||"AMFI scheme")+'</small></div></div><div class="fund-stats"><div><small>Latest published NAV</small><b>'+(x.nav==null?"—":formatINR(x.nav))+'</b></div><div><small>NAV date</small><b>'+safeText(x.nav_date||"—")+'</b></div><div><small>Scheme code</small><b>'+safeText(x.scheme_code)+'</b></div><div><small>Source</small><b>AMFI</b></div></div><a class="text-btn" href="https://www.amfiindia.com/net-asset-value/nav-download" target="_blank" rel="noopener">Verify on AMFI ↗</a></div>').join("");
 const p=document.createElement("p");p.className="footnote";p.textContent="Official AMFI published NAV catalogue · "+rows.length.toLocaleString("en-IN")+" schemes. NAV is not a return figure, live executable price or recommendation.";
 const old=el.nextElementSibling;if(old&&old.classList.contains("footnote"))old.remove();el.after(p);
}
function renderNSEFilings(rows){
 let el=$("#research-filings");if(!el)return;
 if(!rows.length){el.textContent="NSE filing feed unavailable or returned no records in this run. Official filings remain accessible at nseindia.com.";return;}
 const pick=(x,keys)=>{for(const k of keys){if(x[k]!=null&&String(x[k]).trim())return x[k]}return "—"};
 el.innerHTML='<div class="panel-head"><div><h3>Recent NSE company filings</h3><p class="muted">Filing discovery only · open the exchange record to inspect source documents.</p></div><span class="pill">'+rows.length+' records</span></div><div class="table-wrap"><table><thead><tr><th>COMPANY / SYMBOL</th><th>PERIOD</th><th>FILING DATE</th><th>DOCUMENT</th></tr></thead><tbody>'+rows.slice(0,30).map(x=>{const name=pick(x,["companyName","company","symbol","sm_name"]);const period=pick(x,["period","periodEnded","period_ended","toDate"]);const date=pick(x,["broadcastDate","broadcast_date","an_dt","filedDate"]);const raw=pick(x,["xbrl","xbrlUrl","xbrl_url","attchmntFile","attachment"]);const url=String(raw).startsWith("http")?String(raw):"";return '<tr><td><b>'+safeText(name)+'</b></td><td>'+safeText(period)+'</td><td>'+safeText(date)+'</td><td>'+(url?'<a class="text-btn" href="'+safeText(url)+'" target="_blank" rel="noopener">Open filing ↗</a>':'NSE filing record')+'</td></tr>'}).join("")+'</tbody></table></div>';
}
function showCompanyCoverage(query){
 const el=$("#research-result");if(!el)return;
 const q=String(query||"").trim().toUpperCase();
 const row=coverageRows.find(x=>String(x.symbol||"").toUpperCase()===q)||coverageRows.find(x=>String(x.company_name||"").toUpperCase().includes(q));
 if(!row){el.textContent="No exact company match in the financial coverage catalogue for "+query+". The NSE universe search remains available; no financial figures have been estimated.";return;}
 const facts=Object.values(row.financial_facts||{});
 const available=facts.filter(x=>x.status==="AVAILABLE");
 const missing=facts.filter(x=>x.status!=="AVAILABLE");
 const multiples=Object.entries(row.valuation||{});
 el.innerHTML='<div class="panel-head"><div><h3>'+safeText(row.company_name)+' ('+safeText(row.symbol)+')</h3><p class="muted">Financial filing coverage · '+safeText(row.company_financial_status)+'</p></div><span class="pill">'+safeText(row.financial_coverage_pct)+'% facts</span></div><div class="research-metrics"><div class="panel"><small>FINANCIAL INPUTS</small><b>'+available.length+'/'+facts.length+'</b><span>Reported values available</span></div><div class="panel"><small>VALUATION MULTIPLES</small><b>'+multiples.filter(([,v])=>v.value!=null).length+'/'+multiples.length+'</b><span>Calculable with verified inputs</span></div><div class="panel"><small>MARKET PRICE</small><b>'+formatINR(row.market_price)+'</b><span>'+safeText(row.price_status)+'</span></div><div class="panel"><small>FILING DATE</small><b>'+safeText(row.last_filed_date||"—")+'</b><span>Source date, if supplied</span></div></div><h3>Financial statement input coverage</h3><div class="table-wrap"><table><thead><tr><th>INPUT</th><th>VALUE</th><th>STATUS</th></tr></thead><tbody>'+facts.map(x=>'<tr><td>'+safeText(x.label)+'</td><td>'+(x.value==null?"—":safeText(x.value))+'</td><td>'+safeText(x.status)+'</td></tr>').join("")+'</tbody></table></div><h3>Valuation multiples</h3><div class="table-wrap"><table><thead><tr><th>MULTIPLE</th><th>VALUE</th><th>STATUS</th><th>MISSING INPUTS</th></tr></thead><tbody>'+multiples.map(([k,v])=>'<tr><td>'+safeText(k)+'</td><td>'+(v.value==null?"—":safeText(v.value)+"x")+'</td><td>'+safeText(v.status)+'</td><td>'+safeText((v.missing_inputs||[]).join(", "))+'</td></tr>').join("")+'</tbody></table></div><p class="footnote">Missing figures are not zero. This catalogue reports data coverage; the NSE filings list below links to original exchange disclosures.</p>';
}
fetch("../investment_catalogue.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("catalogue HTTP "+r.status);return r.json()}).then(data=>{
 const live=(data.stocks||[]).filter(x=>x.symbol);
 if(live.length){
  demoStocks.splice(0,demoStocks.length,...live.map(x=>({symbol:String(x.symbol),name:x.company_name||x.symbol,price:formatINR(x.close),change:x.day_change_pct==null?"EOD":(Number(x.day_change_pct)>=0?"+":"")+Number(x.day_change_pct).toFixed(2)+"%",up:x.day_change_pct==null?true:Number(x.day_change_pct)>=0,cap:"—",sector:x.sector||"Unclassified",group:"all",logo:String(x.symbol).slice(0,1),data_status:x.data_status||"EOD_NOT_LIVE"})));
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
fetch("../company_data_coverage.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error("coverage HTTP "+r.status);return r.json()}).then(data=>{coverageRows=data.companies||[];}).catch(err=>console.warn("Company coverage unavailable:",err));
$("#research-run").onclick=()=>{const q=$("#research-company").value.trim();if(!q){$("#research-result").textContent="Enter a company name or NSE symbol.";return;}if(coverageRows.length)showCompanyCoverage(q);else $("#research-result").textContent="Company coverage catalogue is not available in this deployment yet. No financial figures are estimated.";};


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
