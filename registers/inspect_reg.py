# which further US registers are published as open bulk files: headers and sizes only
import subprocess, functools, re, json
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
def head(tag, u):
    r = subprocess.run(["curl", "-sSLkI", "--max-time", "60", "-A", UA, u], capture_output=True); print("P", tag, [x.strip()[:140] for x in r.stdout.decode("utf8", "replace").split("\n") if re.match(r"(HTTP|content-(type|length|disp)|last-mod|location)", x, re.I)][-6:], r.stderr[-90:])
def get(u, n=None, t=90):
    r = subprocess.run(["curl", "-sSLk", "--max-time", str(t), "-A", UA] + (["-r", f"0-{n}"] if n else []) + [u], capture_output=True); return r.stdout.decode("utf8", "replace")
head("VA", "https://cis.scc.virginia.gov/DataSales/DownloadBEDataSalesFile")
t = get("https://www.scc.virginia.gov/businesses/business-faqs/bulk-data/"); print("VA page", len(t), re.findall(r'href="([^"]*(?:[Dd]ata|csv|zip)[^"]*)"', t)[:12])
for dom, ds in (("mydata.iowa.gov", "ez5t-3qay"), ("data.delaware.gov", "5zy2-grhr"), ("data.vermont.gov", "k6dt-5tn9"), ("data.wa.gov", "gaiq-2bpr")):
    n = get(f"https://{dom}/resource/{ds}.json?$select=count(*)"); h = get(f"https://{dom}/resource/{ds}.csv?$limit=1").split("\n")[0]; print("P", dom, ds, n.strip()[:120], h[:900])
for q in ("business entities", "corporations", "registered business", "business licenses", "limited liability company officers", "beneficial owner"):
    j = get(f"https://api.us.socrata.com/api/catalog/v1?q={q.replace(' ', '%20')}&only=datasets&limit=40&order=relevance")
    try: L = json.loads(j)["results"]
    except ValueError: print("cat", q, j[:100]); continue
    for x in L:
        r = x["resource"]; c = [y.lower() for y in r.get("columns_name", [])]
        if any(re.search(r"entity|corp|business name|company|legal name|licensee", y) for y in c): print("CAT", q, "|", x["metadata"]["domain"], r["id"], r["name"][:70], "|", r.get("updatedAt", "")[:10], r.get("page_views", {}).get("page_views_total"), len(c), c[:9])
for tag, u in (("WY", "https://wyobiz.wyo.gov/Business/Database.aspx"), ("OH", "https://www.ohiosos.gov/businesses/business-reports/download-business-report/"), ("DC", "https://opendata.dc.gov/api/search/v1/collections/dataset/items?q=corporate%20registration"), ("NJ", "https://data.nj.gov/resource/")): head(tag, u)
