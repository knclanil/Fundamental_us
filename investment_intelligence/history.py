"""Period-level research; reported dates, latest vintage, no synthetic quarters."""
import numpy as np
import pandas as pd
from .engine import normalize

def calculate(raw):
    frames=[]
    for freq,g in raw.groupby(raw.frequency.str.lower()):
        if freq not in ('annual','quarterly','ttm','half-yearly'): continue
        x=normalize(g); x['frequency']=freq; frames.append(x)
    x=pd.concat(frames,ignore_index=True).sort_values(['market','company_id','frequency','period_end'])
    keys=['market','company_id','frequency']; out=[]
    def ratio(a,b): return a/b.where(b>0)
    for _,h in x.groupby(keys,sort=False):
        h=h.copy().reset_index(drop=True); annual=h.frequency.iloc[0]=='annual'; q=h.frequency.iloc[0]=='quarterly'
        dates=h.period_end; prior=[]
        for d in dates:
            hits=h.index[(d-dates).dt.days.between(350,380)];prior.append(hits[0] if len(hits)==1 else -1)
        p=h.reindex(prior).reset_index(drop=True)
        h['debt']=h.debt.where(h.market.eq('India'),h.short_debt+h.long_debt)
        prevdebt=p.debt.where(h.market.eq('India'),p.short_debt+p.long_debt)
        for k in ['revenue','income','eps']:
            h[k+'_growth']=ratio(h[k],p[k])-1
        for k,source in [('gross_margin','gross'),('operating_margin','ebit'),('net_margin','income')]: h[k]=ratio(h[source],h.revenue)
        h['current_ratio']=ratio(h.current_assets,h.current_liabilities);h['debt_assets']=ratio(h.debt,h.assets)
        h['interest_coverage']=ratio(h.ebit,h.interest.abs())
        h['fcf']=h.ocf-h.capex.abs();h['cash_conversion']=ratio(h.ocf,h.income)
        # Quarterly cash-flow duration not independently certified in either market.
        if q: h[['fcf','cash_conversion','ocf','capex','dividends']]=np.nan
        h['fcf_margin']=ratio(h.fcf,h.revenue)
        h['margin_change']=h.operating_margin-ratio(p.ebit,p.revenue)
        h['share_growth']=ratio(h.shares,p.shares)-1
        gap=dates.diff().dt.days.between(350,380) if annual else dates.diff().dt.days.between(70,110) if q else pd.Series(False,index=h.index)
        h['growth_acceleration']=h.revenue_growth.diff().where(gap)
        if annual or h.frequency.iloc[0]=='ttm':
            for k,base in [('roe','equity'),('roa','assets')]:h[k]=ratio(h.income,(h[base]+p[base])/2).where((h[base]>0)&(p[base]>0))
            cap=h.equity+h.debt-h.cash;pc=p.equity+prevdebt-p.cash;tax=ratio(h.tax,h.pretax);nopat=(h.ebit*(1-tax)).where(tax.between(0,.5))
            h['roic']=ratio(nopat,(cap+pc)/2).where((cap>0)&(pc>0))
            h['roce']=ratio(h.ebit,((h.assets-h.current_liabilities)+(p.assets-p.current_liabilities))/2)
            h['accrual_ratio']=ratio(h.income-h.ocf,(h.assets+p.assets)/2)
            h['incremental_roic']=ratio(nopat-p.ebit*(1-ratio(p.tax,p.pretax)).where(ratio(p.tax,p.pretax).between(0,.5)),cap-pc)
            payout=ratio(h.dividends.abs(),h.income);h['sustainable_growth']=(h.roe*(1-payout)).where(payout.between(0,1))
        if annual:
            for k,src in [('revenue_consistency','revenue_growth'),('earnings_volatility','income_growth'),('margin_stability','operating_margin'),('fcf_consistency','fcf')]:
                valid=gap.rolling(3,min_periods=3).sum().eq(3)
                h[k]=(h[src].gt(0).where(h[src].notna()).rolling(4,min_periods=4).mean() if k in ('revenue_consistency','fcf_consistency') else h[src].rolling(4,min_periods=4).std()).where(valid)
        out.append(h)
    return pd.concat(out,ignore_index=True).replace([np.inf,-np.inf],np.nan)
