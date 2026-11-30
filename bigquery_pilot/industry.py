"""Industry-specific US GAAP candidates; absence is not proof of non-reporting."""
EXTENSIONS={
 'banking':{'net_interest_income':('InterestIncomeExpenseNet','income_statement','USD'), 'noninterest_income':('NoninterestIncome','income_statement','USD'), 'noninterest_expense':('NoninterestExpense','income_statement','USD'), 'credit_loss_provision':('ProvisionForCreditLosses','income_statement','USD'), 'deposits':('Deposits','balance_sheet','USD'), 'loans_net':('LoansAndLeasesReceivableNetReportedAmount','balance_sheet','USD')},
 'energy':{'exploration_expense':('ExplorationExpense','income_statement','USD'), 'asset_retirement_obligation':('AssetRetirementObligation','balance_sheet','USD')},
 'reit':{'rental_revenue':('OperatingLeaseLeaseIncome','income_statement','USD'), 'real_estate_net':('RealEstateInvestmentPropertyNet','balance_sheet','USD')},
 'retail':{}, 'technology':{}}
ALIASES={'cost_of_revenue':['CostOfGoodsAndServicesSold','CostOfGoodsSold'], 'short_term_investments':['MarketableSecuritiesCurrent'], 'long_term_investments':['MarketableSecuritiesNoncurrent'], 'purchase_investments':['PaymentsToAcquireAvailableForSaleSecuritiesDebt'], 'sale_investments':['ProceedsFromSaleOfAvailableForSaleSecuritiesDebt'], 'maturity_investments':['ProceedsFromMaturitiesPrepaymentsAndCallsOfAvailableForSaleSecurities'], 'interest_income':['InterestAndDividendIncomeOperating','InterestIncomeOperating']}
def applicable(industry,metric):
    # Unclassified balance sheets do not require conventional current/noncurrent totals.
    return not (industry=='banking' and metric in {'gross_profit','cost_of_revenue','current_assets','current_liabilities','liabilities_noncurrent','noncurrent_assets'})
