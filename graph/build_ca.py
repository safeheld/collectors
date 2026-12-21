"""Canada into the graph: every federal corporation from Corporations Canada open data (active business corporations,
other active corporations, inactive and dissolved), keyed by corporation number, with name, act, status, incorporation
date and province of registered office. Prints the header of each file and counts only."""
import csv, io, os, sys, urllib.request, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8)
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
FILES = [("corporations-active-cbca-en.csv", "active"), ("corporations-active-non-cbca-en.csv", "active"), ("corporations-inactive-or-dissolved-cbca-en.csv", "inactive or dissolved")]
W = Writer("ca-v1", ["entities", "ids", "links"]); st = collections.Counter(); day = time.strftime("%Y-%m-%d")
def col(h, *ws):
    for i, x in enumerate(h):
        if all(w in x.lower() for w in ws): return i
    return None
for fn, default_status in FILES:
    t = urllib.request.urlopen(urllib.request.Request("https://d4bf66bykfyaf.cloudfront.net/" + fn, headers=UA), timeout=900).read().decode("utf-8-sig", "ignore")
    rd = csv.reader(io.StringIO(t)); h = next(rd); print(fn, "header", h[:20], flush=True)
    ci, ni, si, di, pi, ai = col(h, "corporation", "number"), col(h, "name"), col(h, "status"), col(h, "date"), col(h, "province"), col(h, "act")
    for r in rd:
        if ci is None or len(r) <= ci or not r[ci].strip(): continue
        num = r[ci].strip().replace("-", "")
        b = company_bid("CA-CORP", num); g = lambda i: (r[i].strip() if i is not None and i < len(r) else "") or None
        W.put("entities", b, {"bid": b, "kind": "company", "name": g(ni), "ids": [f"CA-CORP:{num}"], "country": "CA", "legal_form": g(ai),
                              "status": g(si) or default_status, "founded": g(di), "region": g(pi), "ev": {"src": "ca-corporations-canada", "file": fn, "seen": day}})
        W.put("ids", b, {"id": f"CA-CORP:{num}", "bid": b, "method": "official_id"}); st["corporations"] += 1
    print(fn, dict(st), flush=True)
W.close(dict(st))
