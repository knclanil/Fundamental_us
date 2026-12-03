"""Explicit asset memberships; candidates require actual source history."""
US_GROUPS = {
 ('Equity','Broad Market'): 'VTI:US Total Stock Market|SPTM:S&P Composite 1500|IWV:Russell 3000|ITOT:US Total Market (S&P)',
 ('Equity','Mega Cap'): 'MGC:US Mega Cap|OEF:S&P 100',
 ('Equity','Large Cap'): 'SPY:S&P 500|IWB:Russell 1000|RSP:S&P 500 Equal Weight',
 ('Equity','Mid Cap'): 'IJH:S&P MidCap 400|MDY:S&P MidCap 400 (SPDR)|IWR:Russell Midcap',
 ('Equity','Small Cap'): 'IJR:S&P SmallCap 600|IWM:Russell 2000',
 ('Equity','Micro Cap'): 'IWC:Russell Microcap',
 ('Equity','Major Market Indices'): 'QQQ:Nasdaq 100|DIA:Dow Jones Industrial Average',
 ('Fixed Income','Broad Bond Market'): 'AGG:US Aggregate Bonds|BND:US Total Bond Market',
 ('Fixed Income','Government Bonds'): 'GOVT:US Treasury Bonds|SHY:US 1–3 Year Treasury Bonds|IEF:US 7–10 Year Treasury Bonds|TLT:US Long-Term Treasury Bonds|EDV:Extended Duration Treasury Bonds',
 ('Fixed Income','Corporate Bonds'): 'LQD:Investment Grade Corporate Bonds|VCSH:Short-Term Corporate Bonds|VCIT:Intermediate Corporate Bonds|VCLT:Long-Term Corporate Bonds|HYG:High Yield Corporate Bonds',
 ('Fixed Income','Inflation Protected'): 'TIP:Inflation-Protected Treasury Bonds|VTIP:Short-Term Inflation-Protected Treasury Bonds',
 ('Fixed Income','Other Debt'): 'MUB:Municipal Bonds|MBB:Mortgage-Backed Securities|FLOT:Floating Rate Bonds|BKLN:Senior Bank Loans|PFF:Preferred and Hybrid Securities',
 ('Commodities','Broad Commodities'): 'DBC:Diversified Commodity Futures',
 ('Commodities','Precious Metals'): 'GLD:Gold|SLV:Silver|PPLT:Platinum|PALL:Palladium',
 ('Commodities','Industrial Metals'): 'CPER:Copper Futures',
 ('Commodities','Energy'): 'USO:West Texas Intermediate Oil Futures|UNG:Natural Gas Futures',
 ('Commodities','Agriculture'): 'DBA:Diversified Agriculture Futures|CORN:Corn Futures|WEAT:Wheat Futures|SOYB:Soybean Futures|CANE:Sugar Futures',
 ('Real Assets','Real Estate'): 'VNQ:US Listed Real Estate|IYR:US Real Estate|REM:Mortgage Real Estate Investment Trusts',
 ('Real Assets','Infrastructure'): 'IFRA:US Infrastructure|AMLP:Energy Infrastructure',
 ('Cash and Cash Equivalents','Treasury Bills'): 'BIL:US Short-Term Treasury Bills|SGOV:US 0–3 Month Treasury Bills|BILS:US 3–12 Month Treasury Bills',
 ('Currencies','US Dollar'): 'UUP:US Dollar Index Fund',
 ('Cash Alternatives','Short Duration'): 'USFR:Treasury Floating Rate Notes|JPST:Ultra-Short Income Bonds',
}
US_ASSETS={}; US_HIERARCHY={}
for group, entries in US_GROUPS.items():
    for entry in entries.split('|'):
        ticker,name=entry.split(':',1); US_ASSETS[ticker]=name; US_HIERARCHY[ticker]=group
GLOBAL_GROUPS={
 'ACWI':('Equity','Broad Market'),'VEA':('Equity','Developed Markets'),'IEMG':('Equity','Emerging Markets'),'GHYG':('Fixed Income','High Yield'),'BWX':('Fixed Income','Government Bonds'),'VT':('Equity','Broad Market'),'URTH':('Equity','Developed Markets'),'VWO':('Equity','Emerging Markets'),
 'BNDW':('Fixed Income','Broad Bond Market'),'EMB':('Fixed Income','Emerging Market Debt'),'EMLC':('Fixed Income','Emerging Market Debt'),
 'DBC':('Commodities','Broad Commodities'),'REET':('Real Assets','Real Estate'),'IGF':('Real Assets','Infrastructure'),
 **{t:('Commodities','Precious Metals') for t in ['GLD','SLV','PPLT','PALL']},
 **{t:('Digital Assets','Digital Assets') for t in ['BTC-USD','ETH-USD']}}
PALETTE={'Equity':'#60A5FA','Fixed Income':'#2DD4BF','Commodities':'#FBBF24','Real Assets':'#A78BFA','Cash and Cash Equivalents':'#94A3B8','Cash Alternatives':'#CBD5E1','Digital Assets':'#FB7185'}
def group(scope,t):
    if scope=='USA':return US_HIERARCHY.get(t,('Other','Other'))
    if scope=='Global':return GLOBAL_GROUPS.get(t,('Other','Other'))
    if t=='LTGILTBEES.NS':return ('Fixed Income','Government Bonds')
    if t=='EBBETF0430.NS':return ('Fixed Income','Target Maturity Bonds')
    if t=='NIFTY_50':return ('Equity','Large Cap')
    if t in ('NIFTY_NEXT_50','NIFTY_100'):return ('Equity','Large Cap')
    if t.startswith('NIFTY'):
        sub=next((name for part,name in [('MICRO','Micro Cap'),('SMALL','Small Cap'),('MID','Mid Cap')] if part in t),'Broad Market')
        return ('Real Assets','Real Estate') if 'REIT' in t else ('Equity',sub)
    if t.startswith(('GOLD','SILVER')):return ('Commodities','Precious Metals')
    if t.endswith('_MCX'):return ('Commodities','Industrial Metals')
    if t.startswith(('TBILL','LIQUID','OVERNIGHT')):return ('Cash and Cash Equivalents','Money Market')
    return ('Fixed Income','Government Bonds' if t.startswith(('GSEC','SDL','LTGILT')) else 'Corporate Bonds')
