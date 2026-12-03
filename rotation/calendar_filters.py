"""Calendar definitions are stored independently of resolved dates."""
import pandas as pd
QUICK={'Last 7 Days':('days',7),'Last 30 Days':('days',30),'Last 90 Days':('days',90),**{f'Last {n} Months':('months',n) for n in (3,6)},**{f'Last {n} Year'+('s' if n!=1 else ''):('years',n) for n in (1,2,3,5,10)}}
OPTIONS=list(QUICK)+['Month to Date','Quarter to Date','Year to Date','Previous Month','Previous Quarter','Previous Year','All Available History','Custom Relative','Custom Absolute']
def resolve(choice,end,first,n=1,unit='months',start=None,finish=None):
    end=pd.Timestamp(end);first=pd.Timestamp(first)
    if choice=='Custom Absolute':return pd.Timestamp(start),min(pd.Timestamp(finish),end)
    if choice=='All Available History':return first,end
    if choice in QUICK:unit,n=QUICK[choice]
    elif choice!='Custom Relative':
        freq={'Month':'M','Quarter':'Q','Year':'Y'}[next(x for x in ('Month','Quarter','Year') if x in choice)]
        period=end.to_period(freq)
        if choice.startswith('Previous'):period-=1;end=period.end_time.normalize()
        return period.start_time,end
    if unit=='quarters':unit='months';n*=3
    return end-pd.DateOffset(**{unit:n}),end
