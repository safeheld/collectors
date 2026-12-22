import urllib.request, re
def st(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=60); return r.status, r.headers.get("Content-Length")
    except Exception as e: return repr(e)[:80]
t = urllib.request.urlopen(urllib.request.Request("https://download.companieshouse.gov.uk/en_monthlyaccountsdata.html", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
print("TEXT", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:1500]); print("HREF", re.findall(r'href="([^"]+)"', t)[:60])
for n in ("Accounts_Monthly_Data-November2026.zip", "Accounts_Monthly_Data-October2026.zip", "archive/Accounts_Monthly_Data-November2025.zip", "Accounts_Monthly_Data-JanToDec2025.zip"): print("HEAD", n, st("https://download.companieshouse.gov.uk/" + n))
