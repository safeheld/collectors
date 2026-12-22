import urllib.request, re, datetime
def st(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=60); return r.status, r.headers.get("Content-Length")
    except Exception as e: return repr(e)[:60]
B = "https://download.companieshouse.gov.uk/"
t = urllib.request.urlopen(urllib.request.Request(B + "en_monthlyaccountsdata.html", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
b = re.sub(r"<(style|script).*?</\1>", " ", t, flags=re.S); print("TEXT", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b))[-1500:])
d = datetime.date(2026, 12, 11)
for k in range(12): print("DAY", d - datetime.timedelta(k), st(f"{B}Accounts_Bulk_Data-{d - datetime.timedelta(k)}.zip"))
for u in ("https://resources.companieshouse.gov.uk/infoAndGuide/faq/accountsDataProduct.shtml",):
    try: print("FAQ", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")))[:1500])
    except Exception as e: print("FAQ", e)
