"""Can the yearly reports of Europe's listed groups be read, how many are there, and how do they set out the companies they own? Prints counts only; keeps a few whole reports in our own storage to write the reader against."""
import collections, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
H = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com"}; A = "https://filings.xbrl.org"
def get(u, t=120):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=t).read()
        except Exception as e: err = e; time.sleep(4 * (k + 1))
    print("failed", type(err).__name__, str(err)[:80], flush=True); return b""
print("robots", get(A + "/robots.txt")[:300])
d = json.loads(get(A + "/api/filings?page%5Bsize%5D=200&page%5Bnumber%5D=1&sort=-date_added") or "{}"); print("filings in all", d.get("meta")); print("fields", sorted((d.get("data") or [{}])[0].get("attributes", {})))
n = collections.Counter(); L = []; p = 1
while p < 200:
    d = json.loads(get(A + f"/api/filings?page%5Bsize%5D=200&page%5Bnumber%5D={p}&include=entity") or "{}")
    if not d.get("data"): break
    for f in d["data"]: a = f["attributes"]; n[a.get("country")] += 1; n["year " + str(a.get("period_end"))[:4]] += 1; L.append((a.get("country"), a.get("period_end"), a.get("report_url"), a.get("json_url"), a.get("package_url"), ((f.get("relationships") or {}).get("entity") or {}).get("data", {}).get("id")))
    p += 1
print("read", len(L), "pages", p, "entities", len({x[5] for x in L})); print(n.most_common(70))
store.put("src/esef/probe/list.json", json.dumps(L).encode()); k = 0
for c in ("DE", "FR", "NL", "IT", "SE", "AT", "ES", "PL"):
    for x in sorted([x for x in L if x[0] == c and x[2] and str(x[1]) >= "2025"], key=lambda x: str(x[5]))[5:200:60][:4 if c == "DE" else 1]:
        b = get(A + x[2], 300)
        if b: store.put(f"src/esef/probe/{c}{k}.xhtml", b); print(c, "report bytes", len(b), flush=True); k += 1
