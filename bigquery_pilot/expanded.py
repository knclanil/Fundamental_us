from fundamentals.filing_forms import ANNUAL, INTERIM, PERIODIC
"""Pilot-only metric expansion. Missing observations are evidence, never zero facts."""
from datetime import date,timedelta
from collections import defaultdict
from .recover_quarterly_metrics import recover, facts

# name: (SEC tag, statement, kind). Cash flow duration facts may be YTD.
GROUPS = {
 'income_statement': '''cost_of_revenue CostOfRevenue
research_and_development ResearchAndDevelopmentExpense
selling_general_administrative SellingGeneralAndAdministrativeExpense
operating_expenses OperatingExpenses
interest_income InterestAndDividendIncomeOperating
interest_expense InterestExpense
other_nonoperating NonoperatingIncomeExpense
pretax_income IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest
income_tax IncomeTaxExpenseBenefit
common_net_income NetIncomeLossAvailableToCommonStockholdersBasic
weighted_average_basic WeightedAverageNumberOfSharesOutstandingBasic
weighted_average_diluted WeightedAverageNumberOfDilutedSharesOutstanding
noncontrolling_income NetIncomeLossAttributableToNoncontrollingInterest
preferred_dividends PreferredStockDividendsAndOtherAdjustments
 discontinued_income IncomeLossFromDiscontinuedOperationsNetOfTax''',
 'balance_sheet': '''short_term_investments ShortTermInvestments
cash_and_short_term_investments CashCashEquivalentsAndShortTermInvestments
receivables AccountsReceivableNetCurrent
inventory InventoryNet
other_current_assets OtherAssetsCurrent
noncurrent_assets AssetsNoncurrent
ppe PropertyPlantAndEquipmentNet
accumulated_depreciation AccumulatedDepreciationDepletionAndAmortizationPropertyPlantAndEquipment
goodwill Goodwill
intangibles IntangibleAssetsNetExcludingGoodwill
long_term_investments LongTermInvestments
deferred_tax_assets DeferredIncomeTaxAssetsNet
other_noncurrent_assets OtherAssetsNoncurrent
accounts_payable AccountsPayableCurrent
accrued_expenses AccruedLiabilitiesCurrent
deferred_revenue_current ContractWithCustomerLiabilityCurrent
deferred_revenue_noncurrent ContractWithCustomerLiabilityNoncurrent
lease_current OperatingLeaseLiabilityCurrent
lease_noncurrent OperatingLeaseLiabilityNoncurrent
deferred_tax_liabilities DeferredIncomeTaxLiabilities
other_current_liabilities OtherLiabilitiesCurrent
other_noncurrent_liabilities OtherLiabilitiesNoncurrent
common_stock CommonStockValue
preferred_stock PreferredStockValue
additional_paid_in_capital AdditionalPaidInCapital
retained_earnings RetainedEarningsAccumulatedDeficit
treasury_stock TreasuryStockValue
accumulated_oci AccumulatedOtherComprehensiveIncomeLossNetOfTax
noncontrolling_interest MinorityInterest''',
 'cash_flow': '''cash_flow_net_income NetIncomeLoss
depreciation_amortization DepreciationDepletionAndAmortization
stock_compensation ShareBasedCompensation
deferred_income_taxes DeferredIncomeTaxExpenseBenefit
other_noncash OtherNoncashIncomeExpense
change_receivables IncreaseDecreaseInAccountsReceivable
change_inventory IncreaseDecreaseInInventories
change_payables IncreaseDecreaseInAccountsPayable
change_other_operating_assets IncreaseDecreaseInOtherOperatingAssets
change_other_operating_liabilities IncreaseDecreaseInOtherOperatingLiabilities
change_working_capital IncreaseDecreaseInOperatingCapital
investing_cash_flow NetCashProvidedByUsedInInvestingActivities
purchase_investments PaymentsToAcquireInvestments
sale_investments ProceedsFromSaleOfInvestments
maturity_investments ProceedsFromMaturitiesPrepaymentsAndCallsOfInvestments
acquisitions PaymentsToAcquireBusinessesNetOfCashAcquired
asset_disposals ProceedsFromSaleOfPropertyPlantAndEquipment
other_investing NetCashProvidedByUsedInOtherInvestingActivities
financing_cash_flow NetCashProvidedByUsedInFinancingActivities
debt_issuance ProceedsFromIssuanceOfLongTermDebt
debt_repayment RepaymentsOfLongTermDebt
stock_issuance ProceedsFromIssuanceOfCommonStock
stock_repurchases PaymentsForRepurchaseOfCommonStock
dividends_paid PaymentsOfDividends
other_financing NetCashProvidedByUsedInOtherFinancingActivities
fx_cash_effect EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents
net_change_cash CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect
beginning_cash CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents
ending_cash CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents'''}
CATALOG={name:(tag,group,'shares' if name.startswith('weighted_average_') else 'USD') for group,lines in GROUPS.items() for name,tag in (line.split() for line in lines.splitlines())}
# Beginning cash and net income are intentionally not duplicated as canonical facts.
SKIP=set()
INSTANT={n for n,(_,g,_) in CATALOG.items() if g=='balance_sheet'}|{'ending_cash'}

def pick(payload,tag,unit,end,start,today):
    candidates=[r for r in facts(payload,tag,unit) if r.get('end')==end and r.get('start')==start and r.get('filed','9999')<=str(today) and r.get('form') in PERIODIC and not r.get('segment') and not r.get('dimensions') and r.get('accn')]
    if not candidates:return None
    latest=max(r['filed'] for r in candidates); candidates=[r for r in candidates if r['filed']==latest]
    if len({r['val'] for r in candidates})!=1:return None
    return max(candidates,key=lambda r:r['accn'])

def expand(payload,rows,today,ticker="AAPL",eps_loader=None):
    from .industry import EXTENSIONS, ALIASES
    from .universe import UNIVERSE
    catalog={**CATALOG,**EXTENSIONS.get(UNIVERSE.get(ticker,(0,""))[1],{})}
    by={(r['fiscal_year'],r['fiscal_period']):r for r in rows}
    evidence=[]
    for r in rows:
        y,q,end=r['fiscal_year'],r['fiscal_period'],r['period_end']; m=r['metrics']; s=r['metric_sources']
        annual=by.get((y,'FY')); previous=by.get((y,'Q'+str(int(q[1])-1))) if q in ('Q2','Q3','Q4') else by.get((y-1,'FY'))
        start=next((v.get('start') for k,v in s.items() if k in ('revenue','net_income') and v.get('start')),None)
        if previous and q!='FY':start=str(date.fromisoformat(previous['period_end'])+timedelta(days=1))
        fy_start=next((v.get('start') for k,v in (annual or r)['metric_sources'].items() if k in ('revenue','net_income') and v.get('start')),None)
        for n,(tag,group,unit) in catalog.items():
            if n in SKIP or m.get(n) is not None:continue
            if n=='beginning_cash':
                if start:
                    opening=str(date.fromisoformat(start)-timedelta(days=1))
                    fact=pick(payload,tag,unit,opening,None,today)
                    if fact: m[n]=fact['val']; s[n]=dict(fact,tag=tag,method='opening_cash_snapshot')
                continue
            if n=='cash_flow_net_income':
                # NetIncomeLoss alone does not establish cash-flow statement scope.
                continue
            instant=group=="balance_sheet" or n in INSTANT
            direct=pick(payload,tag,unit,end,None if instant else start,today) if instant or start else None
            if not direct and (instant or start):
                for alias in ALIASES.get(n,[]):
                    direct=pick(payload,alias,unit,end,None if instant else start,today)
                    if direct: tag=alias; break
            if direct:
                m[n]=direct['val'];s[n]=dict(direct,tag=tag,method='reported');continue
            if group in ('cash_flow','income_statement') and unit=='USD' and not instant and q in ('Q2','Q3','Q4') and previous and fy_start:
                # Same-concept recovery only until cross-tag accounting equivalence is verified.
                a=b=None
                for candidate in (tag,*ALIASES.get(n,[])):
                    a=pick(payload,candidate,unit,end,fy_start,today); b=pick(payload,candidate,unit,previous['period_end'],fy_start,today)
                    if a and b:
                        tag=candidate; break
                if a and b:
                    m[n]=a['val']-b['val'];s[n]=dict(method='ytd_difference',current=a,previous=b,tag=tag)
        if ticker!='JPM' and m.get('liabilities_noncurrent') is None:
            total=pick(payload,'Liabilities','USD',end,None,today)
            current=pick(payload,'LiabilitiesCurrent','USD',end,None,today)
            if total and current and total['accn']==current['accn'] and total['val']>=current['val']:
                m['liabilities_noncurrent']=total['val']-current['val']
                s['liabilities_noncurrent']=dict(method='DERIVED_LIABILITIES_MINUS_CURRENT',total=total,current=current)
        if q=='Q4' and annual:
            from fundamentals.normalize import INSTANT as CORE_INSTANT
            for n in CORE_INSTANT | INSTANT | {n for n,(_,g,_) in catalog.items() if g=='balance_sheet'}:
                if n in annual['metrics'] and n in annual['metric_sources']:
                    m[n]=annual['metrics'][n]; s[n]=annual['metric_sources'][n]
        if q=='Q4':
            for n in ('weighted_average_basic','weighted_average_diluted'):
                if m.get(n) is None and eps_loader:
                    recovered=eps_loader(end,n)
                    if recovered: m[n]=recovered['value']; s[n]=recovered
            for item in recover(payload,y,q):
                n=item['metric']
                if item['period_end']==end and item['value'] is not None and item.get('filing_date','9999')<=str(today) and m.get(n) is None:
                    m[n]=item['value'];s[n]=item
                if m.get(n) is None and n.startswith('eps_') and eps_loader:
                    recovered=eps_loader(end,n)
                    if recovered:
                        m[n]=recovered['value']; s[n]=recovered
                        item.update(recovered,status='RECOVERED')
                if m.get(n) is not None:
                    item.update(value=m[n],period_end=end,status='RECOVERED',acquisition_method=s.get(n,{}).get('method',item['acquisition_method']))
                evidence.append(dict(item,ticker=ticker))
    return evidence
