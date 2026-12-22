"""Danish annual reports: which facts the machine-readable reports carry. Prints field names and counts only."""
import json, re, subprocess, collections, time
from concurrent.futures import ThreadPoolExecutor
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
def get(u, *a, t=120): return subprocess.run(["curl", "-sSL", "--compressed", "--max-time", str(t), "-A", UA, *a, u], capture_output=True)
B = "http://distribution.virk.dk/offentliggoerelser/_search"
def q(body): return json.loads(get(B, "-X", "POST", "-H", "content-type: application/json", "-d", json.dumps(body)).stdout)
C = collections.Counter(); docs = []
for d in ("2026-06-01", "2026-05-20", "2025-11-12", "2025-07-10"):
    s = time.time(); r = q({"size": 100, "query": {"range": {"offentliggoerelsesTidspunkt": {"gte": d, "lt": d + "T23:59:59"}}}}); print("P day", d, r["hits"]["total"], round(time.time() - s, 1))
    for x in r["hits"]["hits"]:
        S = x["_source"]; C[S.get("offentliggoerelsestype"), S.get("omgoerelse"), S.get("regNummer") is not None] += 1
        for y in S.get("dokumenter") or []:
            C["doc", y.get("dokumentType"), y.get("dokumentMimeType")] += 1
            if y.get("dokumentMimeType") == "application/xml" and "AARSRAPPORT" in str(y.get("dokumentType")): docs.append(y["dokumentUrl"])
    print("P regnskab", json.dumps(S.get("regnskab"))[:300])
print("P kinds", C.most_common(20)); s = time.time()
try: r = q({"size": 5000, "_source": ["cvrNummer"], "query": {"range": {"offentliggoerelsesTidspunkt": {"gte": "2026-06-01", "lt": "2026-06-03"}}}}); print("P big page", r["hits"]["total"], len(r["hits"]["hits"]), round(time.time() - s, 1))
except Exception as e: print("P big page", type(e).__name__)
with ThreadPoolExecutor(8) as ex: T = [x.stdout.decode("utf8", "replace") for x in ex.map(get, docs)]
print("P fetched", len(T), "in", round(time.time() - s, 1), "bytes", sum(map(len, T)) // max(1, len(T))); tag = collections.Counter(); one = collections.defaultdict(collections.Counter)
for t in T:
    for x in set(re.findall(r"<(?:[\w.-]+:)?([A-Z]\w+)[ >]", t)): tag[x] += 1
print("P tags", [(a, b) for a, b in tag.most_common(420)])
print("P members", collections.Counter(x for t in T for x in set(re.findall(r'dimension="[\w-]+:(\w+)"', t))).most_common(30))
