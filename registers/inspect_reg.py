import urllib.request, re, json, urllib.parse
UA={"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"}
def g(u, n=None, h={}):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **h}), timeout=90); return r.status, dict(r.headers), r.read(n) if n else r.read()
def t(name, u, n=1500, h={}):
    try:
        s, hd, b = g(u, n, h); print(name, s, {k: v for k, v in hd.items() if k.lower() in ("content-length", "content-type", "last-modified")}, repr(b[:n]).replace("\\n", " | ")[:n])
    except Exception as e: print(name, repr(e)[:200])
t("FR", "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/ratios_inpi_bce", 3000)
t("FRcsv", "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/ratios_inpi_bce/exports/csv?limit=3", 1500)
t("SE", "https://vardefulla-datamangder.bolagsverket.se/arsredovisningar-bulkfiler/", 2500)
t("SE2", "https://vardefulla-datamangder.bolagsverket.se/", 2500)
for q in ("gada pārskat", "financial data annual", "finanšu dati"):
    try:
        d = json.loads(g("https://data.gov.lv/dati/api/3/action/package_search?rows=8&q=" + urllib.parse.quote(q))[2])["result"]["results"]
        for p in d: print("LV", p["name"], [(r.get("name"), r.get("url"), r.get("size")) for r in p["resources"]][:8])
    except Exception as e: print("LV", e)
try:
    b = g("https://avaandmed.ariregister.rik.ee/et/avaandmete-allalaadimine")[2].decode("utf-8", "ignore"); print("EE", sorted(set(re.findall(r'href="([^"]+\.(?:zip|csv|json|xml)[^"]*)"', b)))[:60])
except Exception as e: print("EE", e)
t("SECf", "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip", 4)
t("SECt", "https://www.sec.gov/files/company_tickers_exchange.json", 300)
t("ESEF", "https://filings.xbrl.org/api/filings?page%5Bsize%5D=2&sort=-processed", 2500)
