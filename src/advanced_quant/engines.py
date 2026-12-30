"""Auditable research primitives for NSE EOD data; no broker execution."""
import math
import numpy as np

def kalman_pairs_signal(price_a, price_b, delta=1e-4, observation_var=1e-3, entry_z=2.0, exit_z=.5, fee_bps=10., slippage_bps=5.):
    a,b=np.asarray(price_a,float),np.asarray(price_b,float)
    if a.ndim!=1 or b.ndim!=1 or len(a)!=len(b) or len(a)<30 or not np.isfinite(a).all() or not np.isfinite(b).all() or (a<=0).any() or (b<=0).any(): raise ValueError("aligned finite positive price arrays with >=30 rows required")
    if delta<=0 or observation_var<=0 or entry_z<=0 or exit_z<=0: raise ValueError("invalid filter parameters")
    x=np.column_stack([np.ones(len(b)),b]); theta=np.zeros(2); cov=np.eye(2)*1e3; q=np.eye(2)*delta; hedge=[]; spread=[]
    for i,h in enumerate(x):
        cov+=q; innovation=a[i]-h@theta; s=float(h@cov@h+observation_var); gain=cov@h/s; theta+=gain*innovation; cov=(np.eye(2)-np.outer(gain,h))@cov; hedge.append(theta[1]); spread.append(innovation)
    zseries=[]; w=min(60,max(20,len(a)//3))
    for i in range(len(a)):
        chunk=np.asarray(spread[max(0,i-w+1):i+1]); sd=float(np.std(chunk,ddof=1)) if len(chunk)>1 else float("nan"); zseries.append((spread[i]-float(np.mean(chunk)))/sd if sd>1e-12 else float("nan"))
    z=zseries[-1]; cost=(fee_bps+slippage_bps)/10000.; edge=abs(z)*float(np.std(spread[-w:],ddof=1))/a[-1] if math.isfinite(z) else 0.
    signal="LONG_SPREAD" if z<=-entry_z else "SHORT_SPREAD" if z>=entry_z else "EXIT" if abs(z)<=exit_z else "HOLD"
    if edge<=cost and signal in ("LONG_SPREAD","SHORT_SPREAD"): signal="COST_FILTERED"
    return {"hedge_ratio":float(hedge[-1]),"intercept":float(theta[0]),"spread":float(spread[-1]),"zscore":z if math.isfinite(z) else None,"signal":signal,"estimated_gross_edge_fraction":edge,"estimated_round_trip_cost_fraction":cost,"hedge_ratio_history":hedge,"spread_history":spread}

def _cdf(x): return .5*(1+math.erf(x/math.sqrt(2)))

def black_scholes(spot,strike,time_years,rate,volatility,option="call",dividend_yield=0.):
    if not all(math.isfinite(float(v)) for v in (spot,strike,time_years,volatility,rate,dividend_yield)) or spot<=0 or strike<=0 or time_years<0 or volatility<0 or option not in ("call","put"): raise ValueError("invalid option inputs")
    if time_years==0 or volatility==0:
        f=spot*math.exp(-dividend_yield*time_years)-strike*math.exp(-rate*time_years); return max(f,0.) if option=="call" else max(-f,0.)
    t=math.sqrt(time_years); d1=(math.log(spot/strike)+(rate-dividend_yield+.5*volatility**2)*time_years)/(volatility*t); d2=d1-volatility*t
    if option=="call": return spot*math.exp(-dividend_yield*time_years)*_cdf(d1)-strike*math.exp(-rate*time_years)*_cdf(d2)
    return strike*math.exp(-rate*time_years)*_cdf(-d2)-spot*math.exp(-dividend_yield*time_years)*_cdf(-d1)

def svi_total_variance(k,a,b,rho,m,sigma):
    k=np.asarray(k,float)
    if b<0 or not -1<rho<1 or sigma<=0: raise ValueError("SVI requires b>=0, -1<rho<1 and sigma>0")
    w=a+b*(rho*(k-m)+np.sqrt((k-m)**2+sigma**2)); return float(w) if w.ndim==0 else w

def fit_svi(log_moneyness,total_variance,max_iter=250):
    k,y=np.asarray(log_moneyness,float),np.asarray(total_variance,float)
    if k.ndim!=1 or y.shape!=k.shape or len(k)<5 or not np.isfinite(k).all() or not np.isfinite(y).all() or (y<=0).any(): raise ValueError("need >=5 finite paired observations and positive total variance")
    span=max(float(np.ptp(k)),.1); p=np.array([max(float(y.min())*.5,1e-6),max(float(np.ptp(y)),.01),0.,float(np.median(k)),span/3]); step=np.array([.02,.03,.2,span/4,span/4])
    def loss(v):
        if v[0]<0 or v[1]<0 or abs(v[2])>=.999 or v[4]<=1e-6:return float("inf")
        return float(np.mean((svi_total_variance(k,*v)-y)**2))
    best=loss(p)
    for _ in range(max_iter):
        changed=False
        for j in range(5):
            for d in (-1,1):
                q=p.copy();q[j]+=d*step[j];q[0]=max(q[0],0);q[1]=max(q[1],0);q[2]=np.clip(q[2],-.98,.98);q[4]=max(q[4],1e-5);v=loss(q)
                if v<best:p,best,changed=q,v,True
        if not changed:step*=.6
        if step.max()<1e-7:break
    return {"a":float(p[0]),"b":float(p[1]),"rho":float(p[2]),"m":float(p[3]),"sigma":float(p[4]),"rmse":math.sqrt(best),"observations":len(k),"arbitrage_free_certified":False}

def avellaneda_stoikov_quotes(mid_price,volatility,risk_aversion,inventory,time_remaining,liquidity,tick_size=.05,fee_bps=0.):
    vals=(mid_price,volatility,risk_aversion,time_remaining,liquidity,tick_size)
    if not all(math.isfinite(float(v)) for v in vals) or mid_price<=0 or volatility<0 or risk_aversion<=0 or time_remaining<0 or liquidity<=0 or tick_size<=0: raise ValueError("invalid market-making inputs")
    g=risk_aversion; s2=volatility**2; reservation=mid_price-inventory*g*s2*time_remaining; half=g*s2*time_remaining/2+math.log1p(g/liquidity)/g; fee=mid_price*fee_bps/10000
    bid=max(tick_size,math.floor((reservation-half-fee)/tick_size)*tick_size); ask=max(bid+tick_size,math.ceil((reservation+half+fee)/tick_size)*tick_size)
    return {"reservation_price":reservation,"bid":bid,"ask":ask,"spread":ask-bid,"inventory":float(inventory),"mode":"SIMULATION_ONLY"}

def purged_walk_forward_splits(n_samples,n_splits=5,test_size=None,purge=0,embargo=0):
    if n_samples<10 or n_splits<2 or purge<0 or embargo<0: raise ValueError("invalid split configuration")
    size=test_size or max(1,n_samples//(n_splits+2)); first=n_samples-n_splits*size
    if first<=purge:raise ValueError("insufficient observations for folds and purge")
    folds=[]
    for i in range(n_splits):
        start=first+i*size;end=min(start+size,n_samples);te=max(0,start-purge);train=np.arange(te);test=np.arange(start,end)
        if len(train) and len(test):folds.append({"train":train,"test":test,"purged":np.arange(te,start),"embargo_after":np.arange(end,min(end+embargo,n_samples))})
    return folds

def deflated_sharpe_ratio(returns,trials=1,periods_per_year=252):
    r=np.asarray(returns,float)
    if r.ndim!=1 or len(r)<3 or not np.isfinite(r).all() or trials<1 or periods_per_year<=0:raise ValueError("finite return vector >=3, trials>=1 required")
    sd=float(np.std(r,ddof=1))
    if sd<=0:return {"sharpe":None,"deflated_sharpe_probability":None,"trials":int(trials),"reason":"zero return variance"}
    sr=float(np.mean(r)/sd*math.sqrt(periods_per_year)); n=max(int(trials),2); e=.5772156649; z=(1-e)*_cdf(0)+e*_cdf(math.sqrt(2*math.log(n))); benchmark=z*math.sqrt(periods_per_year/len(r)); skew=float(np.mean(((r-r.mean())/sd)**3)); kurt=float(np.mean(((r-r.mean())/sd)**4)); se=math.sqrt(max(1e-12,(1-skew*sr/math.sqrt(periods_per_year)+(kurt-1)*sr*sr/(4*periods_per_year))/len(r))); prob=_cdf((sr-benchmark)/se)
    return {"sharpe":sr,"selection_bias_benchmark":benchmark,"deflated_sharpe_probability":prob,"trials":int(trials),"observations":len(r),"skew":skew,"kurtosis":kurt,"method":"approximate_psr_expected_max_sharpe","warning":"Approximation; account for dependence, non-normality and every attempted trial."}
