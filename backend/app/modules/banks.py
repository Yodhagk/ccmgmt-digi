"""Reference list of card-issuing banks by country.

A curated starting list, not an authoritative register: banks merge, rename and leave markets, so review
it before a release. Users can always type a bank that is missing.

`global` = an international group operating in that market; `local` = headquartered there.
"""
from __future__ import annotations


def _country(name: str, currency: str, global_banks: str, local_banks: str) -> dict:
    return {"name": name, "currency": currency,
            "global": global_banks.split("|") if global_banks else [], "local": local_banks.split("|")}


COUNTRIES: dict[str, dict] = {
    "IN": _country("India", "INR", "American Express|DBS Bank|Deutsche Bank|HSBC|Standard Chartered",
                   "Axis Bank|Bank of Baroda|Canara Bank|Federal Bank|HDFC Bank|ICICI Bank|IDFC FIRST Bank|"
                   "IndusInd Bank|Kotak Mahindra Bank|Punjab National Bank|RBL Bank|SBI Card|Yes Bank"),
    "US": _country("United States", "USD", "Barclays|HSBC|TD Bank",
                   "American Express|Bank of America|Capital One|Chase|Citibank|Discover|PNC|Truist|U.S. Bank|"
                   "Wells Fargo"),
    "GB": _country("United Kingdom", "GBP", "American Express|Citibank|Santander",
                   "Barclaycard|HSBC UK|Lloyds Bank|Monzo|Nationwide|NatWest|Starling Bank|TSB|Virgin Money"),
    "CA": _country("Canada", "CAD", "American Express|HSBC",
                   "BMO|CIBC|National Bank of Canada|RBC|Scotiabank|Tangerine|TD Canada Trust"),
    "AU": _country("Australia", "AUD", "American Express|HSBC",
                   "ANZ|Bank of Queensland|Bendigo Bank|Commonwealth Bank|Macquarie|NAB|Westpac"),
    "NZ": _country("New Zealand", "NZD", "American Express", "ANZ|ASB|BNZ|Kiwibank|Westpac"),
    "SG": _country("Singapore", "SGD", "American Express|Citibank|HSBC|Maybank|Standard Chartered",
                   "DBS Bank|OCBC|UOB"),
    "HK": _country("Hong Kong", "HKD", "American Express|Citibank|DBS Bank|Standard Chartered",
                   "Bank of China (Hong Kong)|Hang Seng Bank|HSBC|Bank of East Asia"),
    "MY": _country("Malaysia", "MYR", "Citibank|HSBC|Standard Chartered|UOB",
                   "AmBank|CIMB|Hong Leong Bank|Maybank|Public Bank|RHB"),
    "PH": _country("Philippines", "PHP", "HSBC|Maybank", "BDO|BPI|Metrobank|RCBC|Security Bank|UnionBank"),
    "JP": _country("Japan", "JPY", "American Express",
                   "Japan Post Bank|JCB|MUFG Bank|Mizuho Bank|Rakuten Card|SMBC"),
    "AE": _country("United Arab Emirates", "AED", "American Express|Citibank|HSBC|Standard Chartered",
                   "ADCB|ADIB|Dubai Islamic Bank|Emirates NBD|First Abu Dhabi Bank|Mashreq|RAKBANK"),
    "SA": _country("Saudi Arabia", "SAR", "American Express|HSBC",
                   "Al Rajhi Bank|Alinma Bank|Arab National Bank|Banque Saudi Fransi|Riyad Bank|"
                   "Saudi National Bank"),
    "DE": _country("Germany", "EUR", "American Express|Barclays|ING|Santander",
                   "Commerzbank|Deutsche Bank|DKB|N26|Postbank|Sparkasse"),
    "FR": _country("France", "EUR", "American Express|HSBC",
                   "BNP Paribas|Boursorama|Crédit Agricole|Crédit Mutuel|La Banque Postale|Société Générale"),
    "ES": _country("Spain", "EUR", "American Express|Deutsche Bank|ING", 
                   "Banco Sabadell|BBVA|Bankinter|CaixaBank|Santander"),
    "IT": _country("Italy", "EUR", "American Express|BNP Paribas (BNL)|Deutsche Bank",
                   "Banco BPM|BPER Banca|Intesa Sanpaolo|Nexi|UniCredit"),
    "NL": _country("Netherlands", "EUR", "American Express", "ABN AMRO|bunq|ING|Rabobank"),
    "CH": _country("Switzerland", "CHF", "American Express", "PostFinance|Raiffeisen|UBS|Zürcher Kantonalbank"),
    "ZA": _country("South Africa", "ZAR", "American Express|HSBC|Standard Chartered",
                   "Absa|Capitec|FNB|Nedbank|Standard Bank"),
    "BR": _country("Brazil", "BRL", "American Express|Santander",
                   "Banco do Brasil|Bradesco|Caixa|Itaú|Nubank"),
    "MX": _country("Mexico", "MXN", "American Express|BBVA|HSBC|Santander|Scotiabank",
                   "Banamex|Banorte|Inbursa"),
}
