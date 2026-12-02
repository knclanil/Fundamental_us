"""Absolute, calendar-window leadership independent of comparison benchmarks."""
import pandas as pd
import numpy as np
PERIODS={'1D':None,'1W':pd.DateOffset(weeks=1),'1M':pd.DateOffset(months=1),'3M':pd.DateOffset(months=3),'6M':pd.DateOffset(months=6),'YTD':None,'1Y':pd.DateOffset(years=1),'3Y':pd.DateOffset(years=3),'5Y':pd.DateOffset(years=5)}

def returns(prices, end):
    end=pd.Timestamp(end); result={}
    for ticker,s in prices.items():
        s=s.dropna().sort_index();s=s[(s>0)&(s.index<=end)]
        row={k:np.nan for k in PERIODS}
        if len(s) and end-s.index[-1]<=pd.Timedelta(days=7):
            for k,offset in PERIODS.items():
                if k=='1D':
                    if len(s)>1:row[k]=s.iloc[-1]/s.iloc[-2]-1
                    continue
                target=pd.Timestamp(end.year-1,12,31) if k=='YTD' else end-offset
                if k in ('1M','3M','6M','1Y','3Y','5Y') and end.is_month_end:
                    target=target+pd.offsets.MonthEnd(0)
                prior=s.loc[:target]
                if len(prior) and target-prior.index[-1]<=pd.Timedelta(days=7):row[k]=s.iloc[-1]/prior.iloc[-1]-1
        result[ticker]=row
    return pd.DataFrame.from_dict(result,orient='index',columns=list(PERIODS))
