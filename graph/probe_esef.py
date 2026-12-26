"""Can the yearly reports of Europe's listed groups be read, how many are there, and how do they set out the companies they own? Prints counts only; keeps a few whole reports in our own storage to write the reader against."""
import collections, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
H = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com"}; A = "https://filings.xbrl.org"
def get(u, t=120):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=t).read()
        except Exception as e: err = e; time.sleep(4 * (k + 1))
    print("failed", type(err).__name__, str(err)[:80], flush=True); return b""
print("robots", get(A + "/robots.txt")[:300]); k = 0
for c in ("DE", "IE", "GB", "FR", "NL", "IT", "SE", "AT", "ES", "PL", "FI", "BE", "DK", "NO", "LU", "GR", "PT"):
    d = json.loads(get(A + f"/api/filings?filter%5Bcountry%5D={c}&sort=-period_end&page%5Bsize%5D=100&page%5Bnumber%5D=1") or "{}"); L = d.get("data") or []; print(c, d.get("meta"), "latest", (L or [{}])[0].get("attributes", {}).get("period_end"), flush=True)
    for f in [f["attributes"] for f in L if str(f["attributes"].get("period_end")) >= "2024" and f["attributes"].get("json_url")][10:90:40]:
        b = get(A + f["json_url"], 300); time.sleep(1)
        if b:
            j = json.loads(b); T = collections.Counter(x["dimensions"]["concept"].split(":")[1] for x in j["facts"].values() if isinstance(x.get("value"), str) and len(x["value"]) > 3000)
            S = {x["dimensions"]["concept"].split(":")[1]: len(x["value"]) for x in j["facts"].values() if "ubsidiar" in x["dimensions"]["concept"] or "InterestsInOther" in x["dimensions"]["concept"] or "CompositionOfGroup" in x["dimensions"]["concept"]}
            store.put(f"src/esef/probe/{k}.json", b); print(k, c, f["period_end"], "bytes", len(b), "facts", len(j["facts"]), "long texts", sum(T.values()), "on subsidiaries", S, flush=True); k += 1
