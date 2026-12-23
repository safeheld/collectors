"""Public contract awards not held before: EU tenders 2024 on (TED search service), Colombia (SECOP II, companies only) and
the UK's Find a Tender. Written as tab-separated totals per supplier and buyer to src/notices/contracts/. Prints counts only."""
import csv, gzip, io, json, os, re, sys, time, urllib.request, urllib.parse, urllib.error, collections, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def req(u, body=None, tries=8, t=180):
    for k in range(tries):
        try:
            r = urllib.request.Request(u, data=json.dumps(body).encode() if body is not None else None, headers={**UA, "Accept": "application/json", **({"Content-Type": "application/json"} if body is not None else {})})
            with urllib.request.urlopen(r, timeout=t) as x: return x.read()
        except urllib.error.HTTPError as e:
            m = e.read()[:600].decode("utf-8", "ignore")
            if e.code in (400, 404, 422): print("HTTP", e.code, m, flush=True); return None
            time.sleep(min(90, float(e.headers.get("Retry-After") or 0) or 6 * (k + 1)))
        except Exception as e: time.sleep(6 * (k + 1))
    print("gave up", u.split("?")[0], flush=True); return None
clean = lambda x: " ".join(str(x or "").split()).replace("\t", " ")
def write(o, rows):
    b = io.StringIO()
    for r in rows: b.write("\t".join(clean(x) for x in r) + "\n")
    store.put(o, gzip.compress(b.getvalue().encode())); print("stored", o, len(rows), flush=True)
def tot(d, k, v, day):
    o = d.get(k)
    if o is None: d[k] = [v, 1, day, day]
    else: o[0] += v; o[1] += 1; o[2] = min(o[2] or day, day or o[2]); o[3] = max(o[3] or day, day or o[3])
def num(x):
    try: v = float(x); return v if 0 <= v < 1e13 else 0.0
    except (TypeError, ValueError): return 0.0
TED = "https://api.ted.europa.eu/v3/notices/search"
FIELDS = ["publication-date", "buyer-name", "buyer-country", "winner-name", "winner-identifier", "winner-country", "tender-value", "tender-value-cur", "result-value-lot", "result-value-cur-lot", "notice-type"]
def ted_probe():
    j = req(TED, {"query": "publication-date>=20261101 AND publication-date<=20261103 AND notice-type IN (can-standard can-social can-desg can-tran)", "fields": FIELDS, "limit": 50, "scope": "ALL", "paginationMode": "ITERATION"})
    if not j: return
    d = json.loads(j); print({k: (type(v).__name__, len(v) if hasattr(v, "__len__") else v) for k, v in d.items()}, flush=True); c = collections.Counter()
    for n in d.get("notices") or []:
        for k, v in n.items(): c[(k, type(v).__name__, type(next(iter(v.values()))).__name__ if isinstance(v, dict) and v else type(v[0]).__name__ if isinstance(v, list) and v else "")] += 1
        w, i, cc, val = n.get("winner-name"), n.get("winner-identifier"), n.get("winner-country"), n.get("tender-value"); c[("sizes agree", len(next(iter(w.values()))) if isinstance(w, dict) and w else len(w or []), len(i or []), len(cc or []), len(val or []))] += 1
    for k, v in c.most_common(60): print(v, k, flush=True)
def secop_probe():
    j = req("https://www.datos.gov.co/resource/jbjy-vk9h.json?" + urllib.parse.urlencode({"$select": "tipodocproveedor,count(*) as n", "$group": "tipodocproveedor", "$order": "n desc", "$limit": "20"})); print((j or b"")[:900].decode(), flush=True)
    j = req("https://www.datos.gov.co/resource/jbjy-vk9h.json?$limit=1"); print(sorted(json.loads(j)[0]) if j else None, flush=True)
def fts_probe():
    j = req("https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?stages=award&limit=5"); d = json.loads(j) if j else {}; print(list(d), len(d.get("releases") or []), list((d.get("releases") or [{}])[0]), (d.get("links") or {}).keys(), flush=True)
    for r in d.get("releases") or []: print([(sorted(p.get("roles") or []), (p.get("identifier") or {}).get("scheme"), sorted(p)) for p in r.get("parties") or []][:3], [sorted(a) for a in r.get("awards") or []][:1], flush=True)
if __name__ == "__main__":
    m = sys.argv[1]
    if m == "probe": ted_probe(); secop_probe(); fts_probe()
