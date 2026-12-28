"""leaders-v1: who runs a company, as the company itself says on its own website (leaders/run.py read the pages; robots.txt obeyed). Only sites proven to be that company's own ("proven": its register number, its full name with its town, or a regulator's record gives the address).
Kept: the person's name, the title, the page. The company keeps the record it already has. It is what the company says about itself, shown as that and never as a register's word. Prints counts only.   Usage: build_leaders.py [test <found.jsonl>]"""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
st = collections.Counter(); W = writer("leaders-v1"); done, seen = set(), set()
def lines():
    if TEST: yield from open(ARGS[0], encoding="utf-8"); return
    P = sorted(k for k, _ in store.ls("src/names/leaders/found/")); print("parts", len(P), flush=True)
    if len(P) < 20: raise SystemExit("not every machine has saved: nothing written")
    for k in P: yield from gzip.decompress(store.get(k)).decode().split("\n")
OWNER = re.compile(r"(?i)\b(owner|proprietor|sole trader|inhaber(?:in)?|eigenaar|eigenaresse|titolare|propri[eé]taire|propietari[oa]|propriet[aá]ri[oa]|[aä]gare)\b(?!['’]?s? rep)")
for l in lines():
    if not l.strip(): continue
    r = json.loads(l); st["companies read"] += 1; st["status " + str(r.get("status"))[:40]] += 1
    if not r.get("proven") or not r.get("people") or r["id"] in done: continue
    done.add(r["id"]); n = 0
    for p in r["people"][:8]:
        nm, role = clean(p.get("name") or ""), clean(p.get("role") or "")[:80]; w = norm(nm)
        if not role or not 2 <= len(w) <= 6 or len(nm) > 70 or is_org(nm): st["person left out"] += 1; continue
        ev = {"src": "company-website", "as_of": r.get("read_on"), "seen": DAY, "url": p.get("page") or f"https://{r['site']}/"}; x = person_bid(f"SITE:{r['id']}|{' '.join(sorted(w))}")
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "method": "unresolved_local", "ev": ev})
        t = "controls" if OWNER.search(role) else "officer_of"
        link(W, {"from": x, "to": r["id"], "type": t, "role": role + " (as the company says on its own website)", "as_of": r.get("read_on"), "status": "active", "basis": "source_states", "conf": 0.8, "method": "unresolved_local", "ev": ev}); st["people"] += 1; n += 1
    st["COMPANIES NAMED"] += n > 0
if not TEST and st["COMPANIES NAMED"] < 20_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
