"""Switzerland into the graph: Zefix companies (UID, legal name, legal form, seat, purpose) from src/reg/<day>/ch/."""
import gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys if k.count("/") > 3 and k.split("/")[3] == "ch"})[-1]
W = Writer("ch-v1", ["entities", "ids", "links"]); st = collections.Counter(); done = set()
for k in sorted(x for x in keys if x.startswith(f"src/reg/{day}/ch/page")):
    recs = {}
    for line in gzip.decompress(store.get(k)).decode().strip("\n").split("\n"):
        try: r = json.loads(line)
        except ValueError: continue
        recs.setdefault(r["c"], r)
    for c, r in recs.items():
        if c in done: continue
        done.add(c); uid = (r.get("uid") or "").replace("-", "").replace(".", "").upper()
        if uid: b = company_bid("CH-UID", uid); ids = [f"CH-UID:{uid}", f"CH-EHRA:{c.rsplit('/', 1)[-1]}"]
        else: b = company_bid("CH-EHRA", c.rsplit("/", 1)[-1]); ids = [f"CH-EHRA:{c.rsplit('/', 1)[-1]}"]
        W.put("entities", b, {"bid": b, "kind": "company", "name": r.get("name"), "ids": ids, "country": "CH", "legal_form": (r.get("form") or "").rsplit("/", 1)[-1] or None,
                              "city": r.get("loc"), "postcode": r.get("pc"), "purpose": r.get("purpose") or None, "status": "active", "ev": {"src": "ch-zefix", "seen": day}})
        for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
        st["companies"] += 1; st["with_uid"] += bool(uid)
W.close(dict(st))
