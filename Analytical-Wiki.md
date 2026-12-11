# MarketAnalytics | Research guide

All examples are illustrative.

## 01 · Start here

### What are we doing?
Navigate the research platform.

### How does it work?
Choose Global, USA or India, then a workspace.

### Why does it matter?
Start broad and drill into the holdings behind a market move.

### How to read the result
Use Rotation for price leadership and Money Flow for trading pressure.

**Keep in mind:** A rising price is not necessarily positive money flow.

### Detailed methodology

Use **Global / USA / India** to select a market, then select an analytical workspace. Rotation measures relative price performance; Money Flow measures estimated trading pressure using daily high, low, close and volume. These are different concepts and can disagree. Start with market leadership or sector net flow, then inspect the underlying exposures and holdings. Money Flow is available for USA and India only. Missing values mean unavailable, not zero. All examples in this Wiki are hypothetical.

## 02 · Market universe and benchmarks

### What are we doing?
Understand what is being compared.

### How does it work?
Check the instrument registry and displayed benchmark.

### Why does it matter?
A comparison is meaningful only when its reference and price basis are understood.

### How to read the result
Check currency, proxy and benchmark before comparing markets.

**Keep in mind:** An ETF proxy is not the entire market.

### Detailed methodology

Global includes country, asset, sector and factor exposures; USA and India include asset, sector and factor exposures. The instrument registry below lists source identifiers and full names. Asset hierarchy uses explicitly selected representative instruments, not averages of constituents. Global rotation prefers VT when available, with ACWI as fallback; USA uses VTI; India prefers Nifty Total Market or Nifty 500. Holdings comparisons may use different available reference proxies: inspect the displayed reference. Global/USA typically use USD and India INR; foreign listings are not automatically currency converted. Price, adjusted price and total-return series are not interchangeable. Commodity futures, currency hedging and geographic exclusions in factor proxies affect interpretation.

## 03 · Market Leadership and Return Quilt

### What are we doing?
Compare absolute returns.

### How does it work?
Divide ending price by starting price, subtract one and express as a percentage.

### Why does it matter?
Find the strongest and weakest exposures over a chosen horizon.

### How to read the result
A move from 100 to 110 is +10%. Sort by the period you care about.

**Keep in mind:** Overlapping returns cannot be added.

### Detailed methodology

**Purpose:** compare absolute performance independently of the benchmark. Return = 100 × (ending price / starting price − 1). Columns: 1D, 1W, 1M, 3M, 6M, YTD, 1Y, 3Y, 5Y. Except 1D (previous available observation), these use calendar offsets; YTD starts at prior year-end. Month-end targets align to month-end. Endpoint and base observations may be up to seven calendar days before their targets. Longer returns are cumulative, not annualized. The ranking period controls sorting. Entirely unavailable rows can be hidden; missing cells remain blank. Overlapping horizons must not be added. Green/red shading describes positive/negative return, not buying/selling pressure.

## 04 · Relative Rotation Graph (RRG)

### What are we doing?
See relative leadership and momentum.

### How does it work?
Compare exposure wealth with benchmark wealth, then measure changes in relative strength.

### Why does it matter?
Distinguish improving leadership from weakening leadership.

### How to read the result
Both coordinates above 100 indicate Leading; inspect the trail for direction.

**Keep in mind:** Quadrants describe history, not future returns.

### Detailed methodology

**Purpose:** identify benchmark-relative leadership and its change. Custom methodology, not proprietary JdK. Pair positive prices on common dates; relative wealth R = exposure / benchmark. Relative strength RS = 100 × R / R lagged N observations; relative momentum RM = 100 × RS / RS lagged M observations. Daily N/M = 63/21; weekly 12/4; monthly 3/1. Weekly/monthly use the last actual common observation in each bucket. X = RS, Y = RM. Leading: both >100; weakening: RS >100, RM <100; lagging: both <100; improving: RS <100, RM >100. A coordinate at 100 is neutral (within numerical tolerance). Green, amber, red and blue identify the four quadrants; gray indicates unavailable. Trails show chronological movement; arrows indicate latest distinct direction. Highlighting dims other exposures; unique-color mode identifies instruments rather than status. Benchmark is shown at (100,100). Rotation is descriptive, not a forecast.

## 05 · Historical comparison

### What are we doing?
Compare historical paths.

### How does it work?
Rebase paired prices to 100 and compare their ratio or difference.

### Why does it matter?
Separate absolute gains from benchmark-relative gains.

### How to read the result
A loss of 2% versus a benchmark loss of 8% is +6 percentage points of excess.

**Keep in mind:** Pairwise starting dates can differ.

### Detailed methodology

Absolute mode rebases exposure and benchmark to 100 on their first common date in the selected interval. Relative index = 100 × rebased exposure / rebased benchmark. Excess = rebased exposure − rebased benchmark, in percentage points. Example: exposure −2%, benchmark −8% gives +6 percentage points. Pairwise start dates can differ. Missing benchmark prevents relative comparison but not absolute leadership. Date and frequency controls affect relative charts; inspect coverage before comparing.

## 06 · Holdings Intelligence and network

### What are we doing?
Explore connected securities.

### How does it work?
Follow reported memberships and classifications from exposure to security.

### Why does it matter?
Understand which holdings sit behind a sector or factor.

### How to read the result
Select a node and inspect its connected exposures.

**Keep in mind:** An edge is membership, not causation or money transfer.

### Detailed methodology

**Purpose:** drill from market, country, sector or factor into connected securities. Nodes represent securities and reference exposures; edges represent reported membership or configured classification, not causation or capital transfers. Company nodes use the supplied identity key (ISIN where available); international identities may be listing-level rather than consolidated issuers. A security can belong to multiple groups. Node color = rotation against market benchmark; edge color = rotation against connected reference. Graph pagination limits rendering, not calculations. Inspect node to see related entities and metrics. Reported sector/country classifications are not ETF constituent proof; factor fund membership is not a measured factor score. Foreign prices may be unavailable until verified ticker mapping exists.

## 07 · Holdings multi-entity performance

### What are we doing?
Compare holdings against references.

### How does it work?
Calculate returns on matched reference endpoints and subtract reference returns.

### Why does it matter?
See whether a holding is leading its reference.

### How to read the result
Compare +12% against +8%: excess is +4 percentage points.

**Keep in mind:** Missing matched prices remain unavailable.

### Detailed methodology

Select entities and optional reference exposures. Each entity/reference pair shows return (%), reference return (%) and excess (percentage points) for 1D, 1W, 1M, 3M, 6M, YTD and 1Y. The reference last session at or before the selected end date anchors the pair. Both must have the same ending and base observations; base is the last reference session at or before the target, within seven calendar days. 1D uses the previous reference session; YTD uses prior December 31. Additional analytical comparisons do not establish membership. Missing matches remain unavailable. Network rotation uses daily 63/21, weekly 12/4 or monthly 3/1; its return window is separate from the comparison table.

## 08 · Money Flow: core calculations

### What are we doing?
Estimate trading pressure.

### How does it work?
Use the close location within the daily high-low range, multiplied by volume or turnover.

### Why does it matter?
Distinguish estimated buying and selling pressure from price performance.

### How to read the result
A close near the daily high produces positive pressure; inspect normalized CMF as well.

**Keep in mind:** This is not observed institutional buying.

### Detailed methodology

Money Flow uses raw daily High (H), Low (L), Close (C), Volume (V), not moving averages of price, RSI or price highs. Money Flow Multiplier M = (2C − H − L)/(H − L). If H = L and the bar is valid, M = 0. Signed volume = M × V. Monetary pressure F = M × C × V. Turnover = C × V. Normalized Chaikin Money Flow (CMF) = sum(M × V)/sum(V), bounded −1 to +1. Net Monetary Flow = sum(F). Relative Volume (RVOL) = mean of last 20 daily volumes / mean of last 50 daily volumes (includes the recent 20). Example: H=110, L=100, C=108, V=1,000 gives M=0.6, signed volume=600, flow=64,800 currency units. This estimates close-location-weighted trading pressure, not actual institutional purchases or fund subscriptions. USA display: USD millions; India: INR crore (10 million rupees). CSV raw monetary fields are unscaled.

## 09 · Money Flow: windows and ranking

### What are we doing?
Rank pressure across time.

### How does it work?
Calculate flow over observation windows and rank by anchor CMF, then net flow.

### Why does it matter?
Find persistent versus recent pressure.

### How to read the result
Change the anchor from 1M to 3M and compare rankings.

**Keep in mind:** Observation windows differ from calendar price-return windows.

### Detailed methodology

1D=1, 1W=5, 1M=21, 3M=63, 6M=126, 9M=189, 1Y=252 available trading observations; YTD uses current calendar-year observations and requires history before January 1. Unlike price-return windows these are observation counts, not calendar offsets. Default anchor 1M. Rank descending anchor CMF, then descending anchor net flow, then ticker ascending; missing values last. RVOL is always 20/50 regardless of anchor. RVOL <1 is contracting; optional filter excludes it and unavailable RVOL. Watchlist empty means all mapped securities. Latest metrics require the security to reach the market snapshot's latest date. Windows require sufficient observations, valid bars and positive total volume; no full exchange-calendar gap check exists.

## 10 · Money Flow: signal rules

### What are we doing?
Identify rule-based pressure patterns.

### How does it work?
Apply CMF, relative volume and persistence thresholds.

### Why does it matter?
Separate early rotation, strong momentum and weakening pressure.

### How to read the result
Read the exact rule below before interpreting a status.

**Keep in mind:** Rules are not validated trading signals.

### Detailed methodology

**Strong Momentum:** all four: anchor CMF ≥0.05; RVOL ≥1.15; CMF >0.05 in at least four of eight periods; CMF 1M > CMF 3M. **Early Rotation:** previous 1W and 1M CMF ≤0.05 and both current values >0.05 on the same observation; RVOL ≥1.25; 6M CMF <0. **Buffered Exit:** previous anchor CMF ≥−0.05 and current anchor CMF <−0.05 with RVOL ≥1.15. **Extended flow:** anchor CMF >0.15, independent warning, not a veto. **Neutral:** inclusive −0.05 to +0.05 unless a higher-priority status applies. Status priority: unavailable anchor/RVOL, exit, early rotation, strong momentum, neutral, negative flow, watch. Independent flags may overlap; status is one label. Previous means previous available observation, not necessarily previous exchange session. The thresholds are user-supplied; independent backtesting has not established their effectiveness.

## 11 · Money Flow: overview and net flow bars

### What are we doing?
See where pressure is concentrated.

### How does it work?
Sum signed monetary pressure and count covered companies above the CMF threshold.

### Why does it matter?
Distinguish broad participation from a few large contributors.

### How to read the result
Positive 100 and negative 70 produce net 30; check breadth alongside it.

**Keep in mind:** Large turnover can dominate absolute pressure.

### Detailed methodology

**Positive pressure** = sum of positive daily security monetary flow; **negative pressure** = sum of negative daily security monetary flow; **net pressure** = their signed sum. Example +100 and −70 gives +30. Accumulation breadth = covered companies with anchor CMF >0.05 / covered companies. Coverage = valid anchor flow securities / selected securities. The diverging group bar chart ranks net pressure; green positive, red negative. Select Sector, Industry or Factor and Focus groups to narrow the latest analytics. Absolute pressure favors heavily traded securities; compare normalized flow and breadth before concluding a group is broadly accumulating.

## 12 · Money Flow: group aggregation and heatmap

### What are we doing?
Compare group pressure over periods.

### How does it work?
Divide summed member flow by summed turnover for each period.

### Why does it matter?
Compare groups of different sizes on a normalized basis.

### How to read the result
Read heatmap rows across periods; check covered members.

**Keep in mind:** Overlapping factor totals must not be added.

### Detailed methodology

Group normalized flow = sum of valid member monetary flow / sum of corresponding monetary turnover, not an average of company CMF. Relative turnover = sum of eligible members' 20-observation mean turnover / sum of their 50-observation mean turnover. This is not share-volume RVOL. The group table shows members, covered, net flow, breadth, momentum count, eight normalized periods, positive/negative pressure and relative turnover; monetary fields are raw currency units except the scaled Flow column. Heatmap columns show independently calculated turnover-weighted flow for eight periods; colors saturate at ±0.20. Eligible members may differ by period. USA uses reported sector classifications; India uses the existing company-master industry field as a broad economic sector (verified against the December 5 export). Detailed industries are unavailable until a verified granular classification is supplied. Sectoral index memberships are separate, overlapping relationships. Missing or conflicting economic classifications are explicitly reported. Factor memberships overlap: never sum factor totals into market flow. Market totals use unique mapped tickers.

## 13 · Money Flow: matrix and treemap

### What are we doing?
Compare intensity and monetary size.

### How does it work?
Plot normalized flow against relative turnover; size marks by absolute net flow.

### Why does it matter?
Distinguish large monetary contributors from strong normalized pressure.

### How to read the result
A large rectangle with weak CMF is not necessarily a momentum leader.

**Keep in mind:** Reference lines are descriptive, not validated group signals.

### Detailed methodology

Matrix X = anchor group normalized flow, Y = relative turnover, bubble size = absolute net monetary flow, color = sign of net flow. Lines at ±0.05 and 1.15 are descriptive reference levels, not validated group signal rules. The treemap groups securities by sector and ticker; rectangle area = absolute anchor net flow, color = company anchor CMF (saturates at ±0.20). Zero and unavailable net flow are excluded. Large rectangles identify monetary contributors, not necessarily strong momentum. Group and watchlist filters affect the latest views; charts do not yet provide universal click-to-filter synchronization.

## 14 · Money Flow: history and company inspector

### What are we doing?
Inspect pressure history.

### How does it work?
Accumulate daily pressure and calculate rolling CMF for selected companies.

### Why does it matter?
See whether pressure is sustained or episodic.

### How to read the result
Compare cumulative pressure with rolling 5, 21 and 63 observation CMF.

**Keep in mind:** Historical groups use current membership.

### Detailed methodology

Historical group chart sums daily monetary flow cumulatively from the first stored date, not overlapping rolling-window totals. Select historical groups; current membership is applied retrospectively, so it is not point-in-time. Group history is hidden when a watchlist or contracting-volume filter is active. The company inspector shows daily pressure, cumulative pressure and rolling 5/21/63-observation CMF from signed volume and volume. The ranked screener displays ticker, RVOL, anchor net flow, eight CMFs, status, volume flag, extended flag, last date and sessions. Signal filter affects the screener and inspector choices; it does not filter earlier charts. Download full metrics exports the filtered rows. Historical as-of screening, signal duration, historical RVOL and a Money Flow knowledge graph are not implemented.

## 15 · Data quality, storage and recovery

### What are we doing?
Check whether data can be trusted.

### How does it work?
Validate prices, identities, coverage and published snapshot integrity.

### Why does it matter?
Avoid interpreting missing or stale data as a market signal.

### How to read the result
Check the effective date and coverage before using any table.

**Keep in mind:** Missing means unavailable, not zero.

### Detailed methodology

Existing warehouse OHLCV extraction is reused; adjusted prices serve price comparisons while raw OHLCV serves Money Flow. Valid bars require finite values, positive low, high ≥ close ≥ low and nonnegative volume. Latest screening rejects duplicate security dates; historical statistics collapse exact duplicates and remove conflicting ticker/date rows. These paths can differ in coverage. Historical group sums can include partial coverage; missing sessions are not imputed. Current mapping is not full exchange coverage. Publication uses compressed Zstandard Parquet, SHA-256 and byte-length manifest checks, default 90 MiB per file and 500 MiB aggregate budgets, splitting eligible large files. Shared US/global prices avoid duplication. Failed mandatory extraction or publication validation should retain the previous generation. Check snapshot date, coverage audit and workflow evidence before interpreting stale or missing values. Money Flow publishes latest, mapping, group history and annual company statistics under flow/.

## 16 · Risk, validation and legacy analytics

### What are we doing?
Understand risk and validation terminology.

### How does it work?
Use historical return distributions, drawdowns and forward-return tests as reference concepts.

### Why does it matter?
Distinguish descriptive analytics from validated strategies.

### How to read the result
Read the detailed definitions before interpreting older risk terminology.

**Keep in mind:** Legacy definitions do not imply an active dashboard feature.

### Detailed methodology

Reference definitions for earlier workspaces, not a claim that all are exposed in the current compact dashboard. Correlation: Pearson correlation of daily returns, historically 30 or 252 observations; clustering uses average linkage on 1 − correlation. Capture: mean exposure daily return / mean benchmark daily return ×100 on benchmark up/down days separately. Drawdown = price / running peak −1. Historical daily conditional value at risk (CVaR) = mean daily returns at or below empirical fifth percentile. Earlier lifecycle validation grouped forward returns over 5, 21, 63 and 126 observations; overlapping samples and current constituents introduce bias. These are not independent strategy backtests. Money Flow validation requires point-in-time membership, next-session execution assumptions, transaction costs, corporate actions, out-of-sample and walk-forward testing; none is established by the current screening rules.

## 17 · Fundamentals, macro and glossary

### What are we doing?
Understand financial and macro terminology.

### How does it work?
Use financial statement ratios and clearly identified macro series.

### Why does it matter?
Avoid confusing business quality, market price and trading pressure.

### How to read the result
Compare profitability and cash generation separately from price leadership.

**Keep in mind:** Negative denominators and financial-sector accounting need care.

### Detailed methodology

Reference definitions from earlier modules: revenue growth = current/prior revenue −1; margin = profit/revenue; ROE = net income/average equity; ROIC = NOPAT/average invested capital; free cash flow = operating cash flow − capital expenditure; P/E = price/EPS. Negative denominators and bank accounting require care. Intermarket ratios divide paired prices and rebase to 100. VIX/India VIX measure implied volatility, not direction. Reported FII/FPI and DII net flows = purchases minus sales; these differ from CMF pressure. Legacy price breadth counts eligible holdings above a moving average; Money Flow breadth uses CMF >0.05 instead. OHLCV = open, high, low, close, volume; ETF = exchange-traded fund; ISIN = International Securities Identification Number; pp = percentage points; YTD = year to date. Source inventories: global_core/market_inventory.json, global_core/holdings_urls.json, india/india_index_sources.json, india/asset_sources.json. No new external provider is required for Money Flow.

## 18 · Leadership and attribution

### What are we doing?
Explain peer leadership and contribution.

### How does it work?
Average covered member returns and divide each return by covered count for contribution.

### Why does it matter?
Identify which holdings explain a covered basket move.

### How to read the result
Compare company excess and contribution separately.

**Keep in mind:** The covered basket is not the official index.

### Detailed methodology

Select a sector, industry or factor. Use compact workspaces for overview, movers, relative leadership, money flow and holding intelligence. Sectoral index attribution is removed; underlying memberships are retained. Covered equal-weight basket return is the mean of member returns; each contribution is member return divided by covered count. Contributions reconcile to the covered basket, not an official index. Relative price return subtracts the basket return; relative monetary flow subtracts peer-excluded turnover-weighted flow. All values are percentage points except monetary pressure. Eight observation windows use common published price endpoints. Current membership is not point-in-time. Missing industries and unresolved classifications are excluded. The cross-group table preserves overlapping memberships; do not add their contributions. No new warehouse tables or publication files are required.

## 19 · Sector and factor exposure

### What are we doing?
See sector and factor overlap.

### How does it work?
Count unique securities in each sector-factor intersection and divide by the selected base.

### Why does it matter?
Understand exposure and drill into underlying companies.

### How to read the result
Switch between counts and percentages; select a row and column.

**Keep in mind:** Sector rows may exceed 100% because factors overlap.

### Detailed methodology

Sector Rotation and Factor Rotation include a collapsible Sector × Factor exposure heatmap for USA and India. Sector view = unique holdings in sector and factor / all verified holdings in sector × 100. Factor view = unique holdings in factor and sector / all holdings in factor × 100. Factor memberships overlap, so sector rows can exceed 100%; factor rows reconcile to 100% including unavailable sector classification. Use Display as to switch between percentage and number of unique holdings. Companies behind the exposure lets you select a row and column and inspect full company names and tickers, including unavailable-sector members in Factor Rotation. Both modes use the same membership intersection. See article 20 for the company research table, leadership and rank migration. Both company selectors support multiple selections; leaving either empty means All. Companies match any selected group within each selector and both selectors together. An empty second selector includes the full eligible base, even without a matching factor or sector. Companies are deduplicated across selected groups; the company export respects these filters. The heatmap itself remains the full exposure matrix. Counts use equal-weight membership, not official fund weights or market capitalization. Source: holdings/{market}-membership.parquet and rotation.flow_dashboard.mapping; no new warehouse tables. India size factors use official Nifty 100 (Large Cap), Nifty Midcap 150 (Mid Cap), and Nifty Smallcap 250 (Small Cap) constituent snapshots. These indices remain available under Assets and are also published as Factors; no market-cap estimates are used. Conflicting size memberships are excluded pending reconciliation. Coverage and unique totals can change as new constituents arrive. Current membership only, independent of historical rotation filters. Global and official weighted exposure are not implemented. Zero means no observed intersection in the published universe, not proof of no exposure in the full market.

## 20 · Exposure leadership and rank migration

### What are we doing?
Identify emerging and weakening leaders.

### How does it work?
Compare company returns with peer means and track historical percentiles.

### Why does it matter?
Distinguish current strength from improving or deteriorating leadership.

### How to read the result
A percentile rise from 25 to 65 is +40 percentile points, not a 40% return.

**Keep in mind:** Lifecycle rules are exploratory and require complete inputs.

### Detailed methodology

**Purpose:** identify current leaders and laggers, recovering companies and weakening former leaders within Companies behind the exposure (USA and India). This is a price-relative research screen, not a valuation or trading signal.

### Controls and coverage

Open Sector Rotation or Factor Rotation → Companies behind the exposure. Empty sector/factor selection means All; multiple selections match any group within a selector and both selectors together. Show membership list only bypasses leadership analysis. Compare against selects Factor, Sector, Industry or Market. The comparison uses the full covered published peer group, before narrowing the displayed companies. It is not the official index return. Industry classification may be unavailable. Return / rank window controls current Status and the rolling return used for percentile history; lifecycle also uses fixed 1M and 6M excess returns. The exposure heatmap itself remains membership-only.

### Summary metrics

| Metric | Definition |
|---|---|
| Companies | Unique selected holdings, including holdings without a verified peer relationship |
| Leaders / Laggers | Peer relationships with positive / negative excess return in the selected window |
| Emerging / recovering | Relationships classified Emerging leader or Recovering |
| Weakening | Relationships classified Deteriorating leader |
| Unavailable relationships | Missing current relative return; lifecycle availability is a separate check |

Metrics are calculated before the research-view, search and status filters. A company can have several factor relationships and different statuses in each. Counts other than Companies refer to relationships; do not sum them as unique companies. Neutral relationships are not included in Leaders or Laggers. The caption reports latest price date and peer coverage.

### Table columns and units

| Column | Interpretation |
|---|---|
| Company / Peer group | Full name and comparison group |
| Lifecycle | Rule-based leadership development stage |
| Status | Leader, Lagger, Neutral or Unavailable for selected window |
| Relative 1M, 3M, 6M, 1Y (and selected period) | Company return minus covered peer mean, in percentage points |
| Prior 6M, Prior 3M, Prior 1M | Historical percentiles using the same selected rolling return window |
| Percentile | Current peer-relative percentile, 0–100; higher is stronger |
| Rank change (3M) | Current percentile minus percentile three months ago, in percentile points |
| Covered peers | Number of valid returns in the peer group, including the company |

Return = 100 × (ending price / base price − 1). Peer return = arithmetic mean of valid company returns, including the company itself. Relative return = company return − peer return; at least two covered peers are required. Example: company +15%, peers +5%, excess +10 percentage points. A company falling 5% while peers fall 15% is also a leader (+10 points). The frontend displays excess with a percent sign but the unit is percentage points; 10.31 means 10.31 points, never 1,031%. CSV Return columns are percentages and Relative columns are percentage points. Positive/negative status uses a numerical tolerance of 0.000000001 points; values within tolerance are Neutral.

Price windows use common published session offsets: 1D=1, 1W=5, 1M=21, 3M=63, 6M=126, 9M=189, 1Y=252; YTD uses the last common session before January 1. Missing endpoint/base prices remain unavailable. Exact duplicate price rows are collapsed and conflicting ticker/date rows removed. Nonpositive/nonfinite prices are excluded. These are observation offsets, not calendar-month returns.

### Historical rank migration

Percentile = 100 × (average ascending rank − 1)/(covered peers − 1); ties use average rank. At least two valid returns are required. Historical snapshots use the same selected rolling return window at earlier endpoints (5, 21, 63 and 126 sessions ago). Example: current percentile 65, prior 3M percentile 25 → +40 percentile points. This is neither a 40% return nor necessarily 40 ranking positions. A rise from 5 to 25 still leaves the company relatively weak. Current membership is applied retrospectively and covered peers may change between dates; historical ranks are not point-in-time backtests.

### Lifecycle rules (first matching rule wins)

| Stage | Exact rule |
|---|---|
| Unavailable | Missing prior 3M percentile, current percentile, 1M or 6M excess |
| Deteriorating leader | Prior 3M percentile ≥70 OR 6M excess >0; AND rank change ≤−20; AND 1M excess <0 |
| Emerging leader | Prior 3M percentile ≤40; rank change ≥20; 1M excess >0 |
| Recovering | 6M excess <0; rank change ≥10 |
| Established leader | 6M and 1M excess >0; current percentile ≥70 |
| Persistent lagger | 6M and 1M excess <0 |
| Mixed / watch | No preceding rule matches |

Rank change in these rules is always the 3M percentile change. Recovering can still be a current Lagger. Money flow and fundamentals do not enter these rules. Thresholds are exploratory, not historically calibrated.

### Research views

| View | What it shows / default order |
|---|---|
| All companies | Relative return table; selected-window excess descending |
| Emerging & recovering | Emerging and Recovering stages; 3M rank change descending |
| Weakening leaders | Deteriorating leaders; 3M rank change ascending |
| Rank migration | Historical and current percentiles, rank change, covered peers; 3M change descending |
| Money flow | Available latest published 1W/1M/3M Chaikin Money Flow (CMF), relative volume (RVOL), as-of date; 3M rank change descending |
| Company history | Select a company; percentile line by peer group, sampled at historical session endpoints (roughly monthly, plus specified offsets), up to 252 sessions back where available |

Search by company name or ticker; optionally filter Status. Table sorting can be changed interactively. Download results exports the filtered analytical rows (all available fields, not only visible columns). Money flow is a separate confirmation layer; CMF ranges −1 to +1 and RVOL compares 20-session to 50-session average volume. Check its own as-of date. It is not observed institutional buying or selling.

### How to interpret recovery and deterioration

Hypothetical examples (relative returns in percentage points):

| Pattern | 1Y | 6M | 3M | 1M | 3M rank change | Interpretation |
|---|---:|---:|---:|---:|---:|---|
| Recovery | −34 | −8 | −4 | +10 | +10 | Recent outperformance after long weakness |
| Weak recovery | −84 | −36 | −17 | −15 | +11 | Rank improving but still underperforming |
| Gradual improvement | −8 | −1 | +1 | +2 | +15 | Developing relative strength |
| Renewed leadership | +15 | −7 | −9 | +10 | +17 | Recent strength after intermediate weakness |
| Potential deterioration | +40 | +20 | −3 | −8 | −30 | Former strength weakening; investigate prior percentile |

These patterns are descriptive, not guaranteed lifecycle labels without all rule inputs. For bottom research, inspect prior and current percentile, recent excess and money flow. For top research, inspect formerly high ranks, declining excess and deteriorating pressure. Relative strength alone does not establish absolute price gains, undervaluation, business recovery or a market top. Fundamental valuation, distance from highs/lows, lifecycle duration, historical industry breadth divergence and unbiased signal validation are not implemented in this workspace. Use Rank migration for prior/current percentiles and CSV for absolute returns. Sources: existing holdings membership and annual price Parquet files, flow latest snapshot; no new warehouse tables.


## 21 · Correlation and Relationships — start here

### What are we doing?
Discover instruments that move together.

### How does it work?
Compare paired return histories across selected instrument types.

### Why does it matter?
Find shared behavior, inverse relationships and close matches.

### How to read the result
Start with the matrix, then inspect a pair or find similar instruments.

**Keep in mind:** Co-movement does not establish causation or outperformance.

### Detailed methodology

**Purpose:** discover which assets, countries, sectors, factors and holdings move together, move inversely or have closely matched returns. Open Global / USA / India → Correlation & Relationships. Select instrument types, analysis window, return frequency and As of date. Country is available in Global; industry is a holdings filter, not an independent return index. USA and India holdings filters use OR within each classification and AND across classifications; empty means unrestricted. Global holdings are limited to published mapped US-listed securities.

| Workspace | Question answered |
|---|---|
| Correlation matrix | Which selected instruments move together? |
| Find similar instruments | Which instruments have similar direction and magnitude? |
| Multi-period comparison | Does the relationship persist across horizons? |
| Rolling relationship | How has the relationship evolved? |

Correlation measures co-movement, not relative outperformance, causation, capital flows or a forecast. See articles 22–25 for formulas, interpretation and coverage.

## 22 · Correlation matrix and multi-period comparison

### What are we doing?
Compare co-movement across horizons.

### How does it work?
Calculate Pearson on returns or Spearman on return ranks.

### Why does it matter?
Distinguish persistent relationships from recent changes.

### How to read the result
A 1M correlation of 0.90 versus 1Y of 0.30 suggests stronger recent co-movement.

**Keep in mind:** Short samples are noisy; overlapping windows are not independent.

### Detailed methodology

**Pearson correlation** = covariance of paired returns / (standard deviation of each return series multiplied together). **Spearman correlation** = Pearson correlation of paired return ranks. Both range from −1 to +1; Spearman measures monotonic association and is less sensitive to extreme magnitudes. +1 means perfect positive association, −1 perfect inverse association, zero little measured association (not proof of independence).

The matrix uses up to 100 selected instruments; rows and columns identify the same instruments. Teal = positive, muted red = negative, neutral gray = near zero; blank = unavailable. Diagonal is 1 only for eligible nonconstant series. Hover or use the numerical table; download CSV for exact values.

Multi-period comparison uses one reference and selected comparison instruments. Columns 1M, 3M, 6M, 9M, 1Y, 2Y, 3Y, 5Y show the selected correlation method ending at the chosen date. Example (hypothetical): 1M 0.90, 3M 0.75, 1Y 0.30 suggests stronger recent co-movement, not proof of a durable change. Windows overlap. A descriptive guide: absolute correlation below 0.2 is small, 0.2–0.4 weak, 0.4–0.6 moderate, 0.6–0.8 strong, above 0.8 very strong; these are interpretation aids, not implemented signal thresholds or significance tests.

## 23 · Find similar instruments — regression and distance

### What are we doing?
Find genuinely close matches.

### How does it work?
Compare correlation, regression sensitivity, tracking error and return distance.

### Why does it matter?
Separate similar direction from similar magnitude.

### How to read the result
Correlation 0.95 with beta 2 is less closely matched in magnitude than beta near 1 with low distance.

**Keep in mind:** Alpha is a raw intercept, not risk-adjusted alpha.

### Detailed methodology

Select a reference; all other instruments in the filtered universe are compared against it. Regression fits comparison return y = alpha + beta × reference return x + residual. Direction matters: reversing reference and comparison changes beta and alpha.

| Column | Calculation / interpretation |
|---|---|
| Pearson / Spearman | Direction and strength of co-movement |
| Beta | Cov(x,y) / Var(x); sensitivity, not correlation |
| Alpha per period (%) | 100 × (mean(y) − beta × mean(x)); raw intercept, not risk-adjusted alpha |
| R squared | Pearson squared; fraction of variation explained by simple regression with intercept |
| Residual volatility (%) | 100 × sample SD of regression residuals × square root of annual periods |
| Tracking error (%) | 100 × sample SD(y − x) × square root of annual periods |
| Return distance (%) | 100 × square root of mean((y − x)²); per-period, not annualized |
| Observations / Coverage (%) | Paired valid returns / expected window count (coverage multiplied by 100) |
| Status | Available, Constant series, or Insufficient coverage or stale endpoint |

Annual periods: daily 252, weekly 52, monthly 12. High positive correlation with beta near 1 and low tracking error and distance suggests close behavior. Hypothetical: correlation 0.95, beta 2 means similar direction but greater sensitivity; correlation 0.95, beta 1 and low distance is a closer match. Low tracking error alone can hide a persistent return difference; distance captures that difference. Sort correlations descending or risk/distance ascending. No composite similarity score. CSV contains the full comparison table.

## 24 · Rolling relationship and correlation stability

### What are we doing?
See whether relationships remain stable.

### How does it work?
Recalculate Pearson correlation over moving windows and summarize valid estimates.

### Why does it matter?
Detect changing or unstable relationships.

### How to read the result
Mean 0.80 with volatility 0.03 is more stable than mean 0.80 with volatility 0.25.

**Keep in mind:** Correlation stability is not price stability.

### Detailed methodology

Select reference and comparison. The chart shows rolling **Pearson** correlation using the selected analysis window and return frequency, across available history through As of. The Pearson/Spearman selector does not change this chart. Each estimate requires sufficient paired observations and a valid final pair.

| Metric | Meaning |
|---|---|
| Rolling observations | Count of valid rolling estimates |
| Mean / Median correlation | Typical relationship |
| Correlation volatility | Sample standard deviation of rolling estimates (lower means more stable correlation, not necessarily lower price risk) |
| Minimum / Maximum | Historical extremes |
| Positive / Negative frequency (%) | Share of valid estimates strictly above / below zero |
| Sign reversals | Adjacent valid estimates with opposite nonzero signs; gaps omitted |
| Change first to last | Last valid estimate minus first valid estimate, not percentage change |

At least 20 valid rolling estimates are required for the stability summary. Example (hypothetical): mean 0.80 with standard deviation 0.03 indicates a more stable positive relationship than mean 0.80 with standard deviation 0.25. Rolling windows overlap; estimates are not independent. No automatic relationship lifecycle labels or lead-lag inference. Download rolling history to inspect dates and gaps.

## 25 · Correlation data coverage and limitations

### What are we doing?
Understand missing correlation results.

### How does it work?
Align valid return observations and enforce coverage and endpoint requirements.

### Why does it matter?
Prevent misleading relationships from incomplete histories.

### How to read the result
Check observation count, coverage and effective date before interpreting a blank.

**Keep in mind:** Currencies and international closing times are not adjusted in V1.

### Detailed methodology

Source: pinned dashboard-data manifest and existing hash-verified Reader. Asset/country/sector/factor series use published ETF/index proxies; holdings use published membership and annual price files. No new warehouse queries, tables or schedules. Current membership is not point-in-time.

Simple return = price(t)/price(t−1) − 1. Positive finite prices only; identical duplicates consolidated, conflicting duplicates excluded. No forward filling or zero filling. Daily dates are the union of observed dates, not a certified exchange calendar. Weekly/monthly use the shared last observed date of completed calendar buckets, not each instrument's last valid price. Missing whole sessions may be undetected.

| Window | Daily expected returns |
|---|---:|
| 1M | 21 |
| 3M | 63 |
| 6M | 126 |
| 9M | 189 |
| 1Y | 252 |
| 2Y | 504 |
| 3Y | 756 |
| 5Y | 1260 |

Weekly/monthly expected count = round(daily count × 52 or 12 / 252). Minimum valid pairs = max(20, ceiling(90% × expected count)); snapshot metrics also require valid returns for both instruments at the final shared endpoint. Constant series have undefined correlation. Short weekly/monthly windows can therefore be unavailable by design. Inspect effective endpoint, observation count and coverage before interpreting. Missing data is not zero correlation.

Published price bases and currencies may differ; no FX conversion or international close-time adjustment. Global holiday differences can reduce coverage. Existing stale USA prices and unmapped securities limit results. No predictive validation, partial correlation, clustering, correlation network, lead-lag, YTD or regime model in V1. Code: rotation/correlation.py; frontend/correlation.py. All examples are hypothetical.