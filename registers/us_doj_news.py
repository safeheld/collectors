"""Every press release of the US Department of Justice (public domain, its own open interface): the record of who was charged, pleaded guilty, or paid to settle.
Titles, dates, offices, topics and the opening text only. Output src/notices/us_doj/<year>.jl.gz. Prints counts only. Usage: us_doj_news.py [newest pages only]"""
import collections, gzip, html, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
from concurrent.futures import ThreadPoolExecutor
U = "https://www.justice.gov/api/v1/press_releases.json?pagesize=50&sort=" + ("date" if len(sys.argv) > 1 and sys.argv[1] else "created") + "&direction=DESC&page={}"; st = collections.Counter()   # the whole record is read in the order the releases were made: by date, many share one day and one in eight was lost between pages
def page(p):
    for t in range(9):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(U.format(p), headers={"User-Agent": "BuckinghamIntelligence/1.0", "Accept": "application/json"}), timeout=90).read())
        except Exception as e: err = str(e)[:80]; time.sleep(10 * (t + 1))
    print("page failed", p, err, flush=True); st["pages_failed"] += 1; return {"results": []}
n = int(page(0)["metadata"]["resultset"]["count"]); pages = min(-(-n // 50), int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else 10**6); print("releases", n, "pages", pages, flush=True)
strip = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
Y = collections.defaultdict(dict)
def rows(p):
    time.sleep(1); return page(p)["results"]   # three at a time, a second apart: well inside the published limit
with ThreadPoolExecutor(3) as ex:
    for i, R in enumerate(ex.map(rows, range(pages))):
        for r in R:
            d = time.strftime("%Y-%m-%d", time.gmtime(int(r.get("date") or 0)))
            Y[d[:4]][r["uuid"]] = {"id": r["uuid"], "date": d, "title": strip(r.get("title")), "url": r.get("url"), "offices": [c.get("name") for c in r.get("component") or []], "topics": [c.get("name") for c in r.get("topic") or []], "text": strip(r.get("body"))[:2500]}
        if i % 500 == 499: print(i + 1, "pages", sum(map(len, Y.values())), flush=True)
for y, R in sorted(Y.items()):
    o = f"src/notices/us_doj/{y}.jl.gz"
    if True:   # what is held stays, new and changed releases are added
        try: old = {r["id"]: r for r in map(json.loads, gzip.decompress(store.get(o)).decode().strip().split("\n"))}
        except BaseException: old = {}
        old.update(R); R = old
    store.put(o, gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in sorted(R.values(), key=lambda r: r["date"])).encode())); st["y" + y] = len(R)
print("stored", dict(st), flush=True); assert st["pages_failed"] < 30
