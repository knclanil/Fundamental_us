from bs4 import BeautifulSoup
from decimal import Decimal
from .disclosure import parse_disclosure

# Reconstructed from user screenshot; not downloaded SEC HTML.
HTML='''<ix:nonNumeric name="us-gaap:EarningsPerShareTextBlock"><table>
<tr><th rowspan="2">Earnings per common share</th><th colspan="2">Three Months Ended September 30,</th><th colspan="2">Nine Months Ended September 30,</th></tr>
<tr><th>2026</th><th>2025</th><th>2026</th><th>2025</th></tr>
<tr><td>Net income attributable to ExxonMobil (millions of dollars)</td><td>15,413</td><td>7,548</td><td>34,121</td><td>22,343</td></tr>
<tr><td>Weighted-average number of common shares outstanding (millions of shares)</td><td>4,140</td><td>4,285</td><td>4,172</td><td>4,328</td></tr>
<tr><td>Earnings (loss) per common share (dollars)</td><td>3.72</td><td>1.76</td><td>8.18</td><td>5.16</td></tr></table>
<p>Earnings (loss) per common share and earnings (loss) per common share – assuming dilution are the same in each period shown.</p></ix:nonNumeric>'''

def test_screenshot_reconstruction():
    assert parse_disclosure(BeautifulSoup(HTML,'html.parser'),'2026-09-30')=={'eps_basic':Decimal('3.72'),'eps_diluted':Decimal('3.72'),'weighted_average_basic':Decimal('4140000000')}
    assert parse_disclosure(BeautifulSoup(HTML,'html.parser'),'2025-09-30')['eps_basic']==Decimal('1.76')

def test_no_equivalence_or_wrong_period():
    soup=BeautifulSoup(HTML.replace('are the same','may differ'),'html.parser')
    assert 'eps_diluted' not in parse_disclosure(soup,'2026-09-30')
    assert not parse_disclosure(soup,'2026-12-31')
