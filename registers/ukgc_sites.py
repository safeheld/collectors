"""Web addresses that the UK Gambling Commission licenses each gambling business to use, active and past (public register, Open Government Licence).
Prints counts only."""
import collections, csv, gzip, io, json, os, re, sys, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
B = "https://www.gamblingcommission.gov.uk/downloads/business-licence-register-"
def rows(n):
    r = urllib.request.Request(f"{B}{n}.csv", headers={"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"})
    return list(csv.DictReader(io.StringIO(urllib.request.urlopen(r, timeout=120).read().decode("utf-8-sig", "ignore"))))
b, d, l = rows("businesses"), rows("domain-names"), rows("licences"); print("fields", list(b[0]), list(d[0]), list(l[0]), flush=True)
col = lambda r, w: next((v for k, v in r.items() if w in k.lower()), "") or ""
name = {col(r, "account number"): col(r, "account name").strip() for r in b}; live = collections.defaultdict(set)
for r in l: live[col(r, "account number")].add(col(r, "status").strip())
out = {}
for r in d:
    m = re.match(r"(?:https?:?/{0,2})?(?:www\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,})", (col(r, "url") or col(r, "domain")).strip().lower()); a = col(r, "account number")
    if m and a in name: out.setdefault(m[1], []).append([a, name[a], col(r, "status").strip()])
print("businesses", len(name), "addresses", len(out), "status", collections.Counter(x[2] for v in out.values() for x in v).most_common(5), "licence status", collections.Counter(s for v in live.values() for s in v).most_common(8), flush=True); assert len(out) > 500
store.put("src/watchlists/ukgc_sites.json.gz", gzip.compress(json.dumps({"sites": out, "accounts": {a: [n, sorted(live[a])] for a, n in name.items()}}, ensure_ascii=False).encode()))
