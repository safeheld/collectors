"""UK companies that are no longer on the live register, by name and number, as Companies House last published them. A company dissolved in 2023 is still
the owner, the employer or the counterparty in older records, so it must be found by name."""
import collections, gzip, json, os, sys
sys.path.insert(0, os.path.dirname(__file__)); from core import *
stamps = sorted({k.split("/")[2] for k, _ in store.ls("src/uk-ch/") if k.count("/") >= 3}); live = set()
def rows(prefix):
    for k, _ in store.ls(prefix):
        if k.endswith(".jl.gz"):
            for l in gzip.decompress(store.get(k)).decode().split("\n"):
                if l: yield json.loads(l)
for r in rows(f"src/uk-ch/{stamps[-1]}/"): live.add((r.get("num") or "").strip().upper())
assert len(live) > 4_000_000
W = Writer("ukgone-v1", ["entities", "ids"]); n = collections.Counter(); done = set()
def put(r, last, by):
    num = (r.get("num") or "").strip().upper()
    if not num or num in live or num in done or not r.get("name"): return
    done.add(num); b = company_bid("GB-CH", num); n[last[:4]] += 1
    W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "name": r["name"], "ids": [f"GB-CH:{num}"], "country": "GB", "status": f"No longer on the live register (left between {last} and {by})", "last_status": r.get("status"),
          "legal_form": r.get("cat"), "activity": r.get("sic"), "founded": r.get("inc"), "postcode": r.get("pc"), "address": r.get("a1"), "city": r.get("town"), "former_names": r.get("prev"), "last_published": last,
          "ev": {"src": "uk-companies-house", "file": "BasicCompanyData " + last, "as_of": last}}.items() if v})
    W.put("ids", b, {"id": f"GB-CH:{num}", "bid": b, "method": "official_id"})
for a, b in zip(reversed(stamps[:-1]), reversed(stamps[1:])):   # companies that left between our own monthly copies
    for r in rows(f"src/uk-ch/{a}/"): put(r, a, b)
for s in sorted({k.split("/")[2] for k, _ in store.ls("src/uk-gone/") if k.count("/") >= 3}):
    for r in rows(f"src/uk-gone/{s}/"): put(r, r["last"], r["gone_by"])
print("companies no longer on the live register", sum(n.values()), "by year last published", dict(sorted(n.items())), flush=True)
W.close({"companies": sum(n.values()), "live_register": stamps[-1]})
