"""Research calculations. Annual inputs only; no implicit missing-value imputation."""
import math
import pandas as pd
import numpy as np
VERSION='1.0.0'
REGISTRY={
 'revenue':('revenue','Total Revenue','PNL'), 'income':('net_income','Net Income','PNL'),
 'ebit':('operating_income','Operating Income','PNL'), 'equity':('equity','Common Stock Equity','BS'),
 'assets':('assets','Total Assets','BS'), 'cash':('cash','Cash And Cash Equivalents','BS'),
 'ocf':('operating_cash_flow','Operating Cash Flow','CF'), 'capex':('capex','Capital Expenditure','CF'),
 'eps':('eps_diluted','Diluted EPS','PNL'), 'shares':('shares','Ordinary Shares Number','BS'),
 'debt':(None,'Total Debt','BS'), 'short_debt':('short_term_debt',None,'BS'), 'long_debt':('long_term_debt',None,'BS'),
 'tax':('income_tax','Tax Provision','PNL'), 'pretax':('pretax_income','Pretax Income','PNL'),
 'interest':('interest_expense','Interest Expense','PNL'), 'gross':('gross_profit','Gross Profit','PNL'),
 'current_assets':('current_assets','Current Assets','BS'), 'current_liabilities':('current_liabilities','Current Liabilities','BS'),
 'da':('depreciation_amortization','Depreciation And Amortization','CF'),
 'dividends':('dividends_paid','Cash Dividends Paid','CF')}
DEPENDENCIES={'roe':['income','equity'],'roic':['ebit','tax','pretax','equity','debt','cash'],'fcf':['ocf','capex'],'graham':['eps','equity','shares'],'lynch':['eps'],'dcf':['ebit','tax','pretax','equity','debt','cash','shares'],'interest_coverage':['ebit','interest']}
WEIGHTS={'roic':20,'operating_margin':15,'cash_conversion':20,'interest_coverage':15,'revenue_cagr':15,'margin_stability':10,'share_growth':5}
def finite(x):
    try:return math.isfinite(float(x))
    except (TypeError,ValueError):return False

def div(a,b):return a/b if finite(a) and finite(b) and b>0 else np.nan

def graham(eps,bv):return math.sqrt(22.5*eps*bv) if finite(eps) and finite(bv) and min(eps,bv)>0 else np.nan

def lynch(eps,growth):return eps*min(growth*100,25) if finite(eps) and finite(growth) and eps>0 and growth>0 else np.nan

def dcf(nopat,net_claims,shares,growth,roic,wacc,terminal=.025,years=5):
    # Reinvestment = growth / return on incremental capital; explicit scenario assumption.
    if not all(map(finite,[nopat,net_claims,shares,growth,roic,wacc,terminal])) or min(nopat,shares,roic)<=0 or not 0<=terminal<wacc or not 0<=growth<roic or terminal>=roic:return np.nan
    pv=sum(nopat*(1+growth)**t*(1-growth/roic)/(1+wacc)**t for t in range(1,years+1))
    tv=nopat*(1+growth)**years*(1+terminal)*(1-terminal/roic)/(wacc-terminal)/(1+wacc)**years
    return max(0,(pv+tv-net_claims)/shares)

def normalize(raw):
    rows=[]
    for market,g in raw.groupby('market'):
        for k,(us,ind,statement) in REGISTRY.items():
            unit=('shares' if market=='USA' else 'SHARES') if k=='shares' else ('USD/shares' if market=='USA' else 'INR/share') if k=='eps' else ('USD' if market=='USA' else 'INR')
            x=g[(g.metric==(us if market=='USA' else ind)) & (g.unit==unit) & (g.statement==('' if market=='USA' else statement))].copy()
            x['key']=k; rows.append(x)
    if not rows:return pd.DataFrame()
    x=pd.concat(rows);x['value']=pd.to_numeric(x.value,errors='coerce');x['period_end']=pd.to_datetime(x.period_end)
    keys=['market','company_id','period_end','key']; x=x.drop_duplicates(keys+['value']);x=x[~x.duplicated(keys,False)&np.isfinite(x.value)]
    return x.pivot(index=keys[:-1],columns='key',values='value').reset_index().reindex(columns=keys[:-1]+list(REGISTRY))

def analyze(raw,metadata,as_of):
    f=normalize(raw); out=[]
    for (market,cid),h in f.groupby(['market','company_id']):
        h=h.sort_values('period_end'); h=h[h.period_end<=pd.Timestamp(as_of)];
        if h.empty:continue
        r=h.iloc[-1]; p=h.iloc[-2] if len(h)>1 and 350<=(r.period_end-h.iloc[-2].period_end).days<=380 else pd.Series(dtype=float)
        d=r.to_dict(); debt=r.debt if market=='India' else r.short_debt+r.long_debt; prevdebt=p.get('debt',np.nan) if market=='India' else p.get('short_debt',np.nan)+p.get('long_debt',np.nan)
        tax=div(r.tax,r.pretax); nopat=r.ebit*(1-tax) if 0<=tax<=.5 else np.nan
        capital=r.equity+debt-r.cash; prevcapital=p.get('equity',np.nan)+prevdebt-p.get('cash',np.nan)
        roic=div(nopat,(capital+prevcapital)/2) if finite(capital) and finite(prevcapital) and min(capital,prevcapital)>0 else np.nan
        fcf=r.ocf-abs(r.capex); margin=div(r.ebit,r.revenue)
        prior=h[(r.period_end-h.period_end).dt.days.between(1050,1140)]
        def cagr(k):
            a=prior.iloc[0][k] if len(prior)==1 else np.nan; b=r[k];return (b/a)**(1/3)-1 if finite(a) and finite(b) and min(a,b)>0 else np.nan
        margins=(h.ebit/h.revenue.where(h.revenue>0)).tail(4)
        stable=-margins.std() if len(margins)==4 and margins.notna().all() and h.period_end.tail(4).diff().dropna().dt.days.between(350,380).all() else np.nan
        d.update(debt=debt,roic=roic,roe=div(r.income,(r.equity+p.get('equity',np.nan))/2),operating_margin=margin,fcf=fcf,cash_conversion=div(r.ocf,r.income),interest_coverage=div(r.ebit,abs(r.interest)),revenue_cagr=cagr('revenue'),eps_cagr=cagr('eps'),margin_stability=stable,share_growth=-cagr('shares'),nopat=nopat,net_claims=debt-r.cash,graham=graham(r.eps,div(r.equity,r.shares)),lynch=lynch(r.eps,cagr('eps')),revenue_growth=div(r.revenue,p.get('revenue',np.nan))-1,prior_margin=div(p.get('ebit',np.nan),p.get('revenue',np.nan)),as_of=as_of,vintage='LATEST_NOT_PIT')
        out.append(d)
    x=pd.DataFrame(out).merge(metadata,on=['market','company_id'],how='left',validate='one_to_one'); x['industry']=x.industry.fillna('Unknown'); x['eligible']=~x.industry.str.contains('bank|financ|insurance|reit|real estate|unknown',case=False,regex=True)&((pd.Timestamp(as_of)-x.period_end).dt.days<=550)
    # US equity/share-class semantics and all enterprise bridge claims require explicit certification.
    for k in ['graham','lynch']:x.loc[~x['per_share_verified'].fillna(False),k]=np.nan
    for k,w in WEIGHTS.items():
        x[k+'_score']=x[k].where(x.eligible).groupby([x.market,x.industry]).transform(lambda s:s.rank(pct=True)*100 if s.count()>=5 else s*np.nan)
    scores=[k+'_score' for k in WEIGHTS];x['coverage']=x[scores].notna().mul(list(WEIGHTS.values())).sum(axis=1)
    x['quality']=x[scores].mul(list(WEIGHTS.values())).sum(axis=1,min_count=len(scores))/100
    x['moat']='Unknown'; x.loc[(x.quality>=75)&(x.roic>.15),'moat']='Quantitative candidate; qualitative evidence required'
    x['revenue_rank']=x.groupby(['market','industry']).revenue.rank(ascending=False,method='min').where(x.industry!='Unknown')
    for name,g,w in [('bear',.02,.13),('base',.05,.11),('bull',.08,.09)]:
        x['dcf_'+name]=[dcf(a,b,c,g,d,w) if e and v else np.nan for a,b,c,d,e,v in zip(x.nopat,x.net_claims,x.shares,x.roic,x.eligible,x.bridge_verified.fillna(False))]
    x['margin_of_safety']=1-x.price.where(x.price>0)/x.dcf_base.where(x.dcf_base>0);x['market_alignment']=np.where(x.relative_3m.notna(),np.where(x.relative_3m>0,'Leading','Lagging'),'Unknown')
    x['classification']=np.select([(x.quality>=75)&(x.margin_of_safety>=.2)&(x.relative_3m>0),(x.quality>=75)&(x.margin_of_safety>=.2),(x.quality>=75),(x.quality<50)&(x.margin_of_safety>=.2)],['Quality value opportunity','Quality value watch','Quality watch','Potential value trap'],default='Unclassified')
    x['missing_inputs']=x.apply(lambda r:','.join(k for k in REGISTRY if not finite(r[k])),axis=1)
    return x
