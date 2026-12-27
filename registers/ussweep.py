"""Which open tables of American states, counties and cities name businesses: asks the shared catalogue of the open-data sites (api.us.socrata.com) and prints each table's title, address, licence, number of lines and column names. Never a line of a table."""
import json, re, sys, urllib.parse, urllib.request, glob, os
from concurrent.futures import ThreadPoolExecutor
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def g(u):
    for t in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read())
        except Exception: pass
code = "\n".join(open(f).read() for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "*", "*.py"))); D = {}
for q in ("business licenses", "active businesses", "business registration", "trade names", "registered businesses", "business entities", "corporations", "sales tax permit", "business tax certificates", "contractor licenses", "professional licenses", "liquor licenses", "food establishments", "vendors", "business owners", "fictitious names", "assumed names", "employers"):
    for off in (0, 100):
        r = g("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"q": q, "only": "dataset", "limit": 100, "offset": off})) or {}
        for x in r.get("results") or []:
            R = x["resource"]; c = " ".join(R.get("columns_name") or []).lower()
            if re.search(r"business.?name|company|entity.?name|trade.?name|dba|legal.?name|taxpayer|licensee|applicant|owner|establishment|vendor|corporation|organization.?name|facility.?name", c): D[R["id"]] = (x["metadata"]["domain"], R["name"], x["metadata"].get("license") or "no licence line", R.get("columns_name") or [], R.get("updatedAt", "")[:10])
print("tables that name businesses", len(D), flush=True)
def n(i):
    r = g(f"https://{D[i][0]}/resource/{i}.json?$select=count(*)%20as%20n"); 
    try: return i, int(r[0]["n"])
    except Exception: return i, -1
with ThreadPoolExecutor(8) as ex: N = dict(ex.map(n, D))
for i in sorted(D, key=lambda i: -N[i]):
    if N[i] < 40000: break
    d, t, l, c, u = D[i]; print(("HELD " if i in code else "     ") + f"{N[i]:>9} {d}/d/{i} | {t[:70]} | {l[:30]} | {u} | {', '.join(c)[:230]}", flush=True)
