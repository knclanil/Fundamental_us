"""Strict display universe and benchmark-relative calculations."""
import json
from pathlib import Path
import pandas as pd
import numpy as np
from .asset_registry import US_ASSETS
ROOT=Path(__file__).resolve().parents[1]
GLOBAL=json.loads((ROOT/'global_core/market_inventory.json').read_text())
INDICES=json.loads((ROOT/'india/india_index_sources.json').read_text())
IND_ASSETS=json.loads((ROOT/'india/asset_sources.json').read_text())
INDIA_SIZE_FACTORS={'NIFTY_100':'Nifty 100 — Large Cap','NIFTY_MIDCAP_150':'Nifty Midcap 150 — Mid Cap','NIFTY_SMALLCAP_250':'Nifty Smallcap 250 — Small Cap'}
INDIA_ASSET_CODES={'NIFTY_TOTAL_MARKET','NIFTY_500','NIFTY_NEXT_50','NIFTY_100','NIFTY_200','NIFTY_LARGEMIDCAP_250','NIFTY_MIDSMALLCAP_400','NIFTY_50','NIFTY_MIDCAP_150','NIFTY_SMALLCAP_250','NIFTY_MICROCAP_250','NIFTY_REITS_INVITS','GSEC_SHORT','GSEC_MEDIUM','GSEC_LONG','GSEC_10Y','SDL_3Y','SDL_5Y','SDL_10Y','AAA_SHORT','AAA_MEDIUM','AAA_LONG','AA_CORPORATE','CORPORATE_B1','CORPORATE_B2','BANKING_PSU_DEBT','LIQUID_INDEX','OVERNIGHT_INDEX','TBILL_91D','TBILL_182D','TBILL_364D','ZINC_MCX','NICKEL_MCX','LEAD_MCX'}
INDIA_ASSETS={x['code']:x['name'] for x in IND_ASSETS if x['code'] in INDIA_ASSET_CODES}
INDIA_ASSETS.update({'GOLDBEES.NS':'Gold — Indian ETF','SILVERBEES.NS':'Silver — Indian ETF','LTGILTBEES.NS':'Long-Term Government Bond ETF','EBBETF0430.NS':'Bharat Bond April 2030','LIQUIDBEES.NS':'Liquid Overnight ETF'})
INDIA_ASSETS.update({'ZINC_MCX':'Zinc — Indian Spot Price','NICKEL_MCX':'Nickel — Indian Spot Price','LEAD_MCX':'Lead — Indian Spot Price'})
BENCH={'Global':('ACWI','Global Broad Equity Market'),'USA':('VTI','US Total Equity Market'),'India':('NIFTY_500','Nifty 500 Price Index')}
MULTI={'Global':['VT','BNDW'],'USA':['VTI','IEF'],'India':['NIFTY_TOTAL_MARKET','GSEC_10Y']}
def universe(scope,cat):
    if scope=='Global':return {t:n for t,n in GLOBAL.get(cat,{}).items() if t!='ISZE'}
    if scope=='India':
        if cat=='asset':return INDIA_ASSETS
        labels = {x['code']:x['name'].replace('FMCG','Fast-Moving Consumer Goods').replace('Nifty IT','Nifty Information Technology').replace('PSU','Public Sector') for x in INDICES if x['category'].lower()==cat}
        if cat=='factor': labels.update(INDIA_SIZE_FACTORS)
        return labels
    if cat=='asset':return US_ASSETS.copy()
    from frontend.exposure_names import USA
    codes={'asset':'VTI QQQ IJH IWM IWC SHY IEF TLT LQD HYG TIP BIL VNQ GLD SLV DBC USO UUP','sector':'XLC XLY XLP XLE XLF XLV XLI XLB XLRE XLK XLU','factor':'IVE IVW MTUM QUAL USMV IWM VYM'}
    return {t:USA[t] for t in codes[cat].split()}
def multi_asset(p,scope):
    # Fixed 60/40 buy-and-hold, no backfill or changing composition.
    a,b=MULTI[scope]
    if a not in p or b not in p:return pd.Series(dtype=float)
    z=p[[a,b]].dropna();z=z[(z>0).all(axis=1)]
    if z.empty:return pd.Series(dtype=float)
    return (z/z.iloc[0]).mul([.6,.4]).sum(axis=1)*100

def aligned(p,b):
    z=pd.concat([p.rename('p'),b.rename('b')],axis=1).dropna().sort_index();return z[(z>0).all(axis=1)]
def historical(p,b,start,end,mode):
    z=aligned(p,b).loc[start:end]
    if z.empty:return z
    z=z/z.iloc[0]*100
    z['relative']=100*z.p/z.b;z['excess']=z.p-z.b
    return z

def rrg(p,b,freq='W-FRI',n=12,m=4):
    z=aligned(p,b)
    if freq!='Daily':
        # Label each bucket by its actual last observation, not a future period end.
        z=z.assign(observed=z.index).resample(freq).last().dropna().set_index('observed')
    r=z.p/z.b;rs=100*r/r.shift(n);rm=100*rs/rs.shift(m)
    return pd.DataFrame({'rs':rs,'rm':rm}).dropna()
