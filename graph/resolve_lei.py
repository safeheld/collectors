"""LEI records whose national registration number is missing or is a regulator's number (Monzo's carries its FCA number, not its
Companies House number) are joined to the national register when country, legal name and postcode all agree and exactly one
company on each side fits. Buckingham inference, labelled as such."""
import gzip, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
import groups
canon = groups.load(skip=("resolve-lei-v1", "resolve-v1"))   # never treat our own last output as already joined
BUILDS = {"GB": "uk-v1", "FR": "fr-v1", "EE": "ee-v1", "NO": "no-v1", "FI": "fi-v1", "LV": "lv-v1", "CZ": "cz-v1", "SE": "se-v1", "CH": "ch-v1", "SK": "sk-v1", "AU": "au-v1", "MX": "mx-v1"}
pc = lambda x: re.sub(r"[^A-Z0-9]", "", str(x or "").upper())
def scan(b):
    for i in range(NS):
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if line: yield line
lei = {}; st = collections.Counter()
for line in scan("uk-v1"):
    if '"src":"gleif"' not in line: continue
    e = json.loads(line); c = (e.get("country") or "")[:2].upper(); z = pc(e.get("postcode"))
    if c not in BUILDS or not z or not e["bid"].startswith("co_") or e["bid"] in canon: continue
    k = key(c, e.get("name"))
    if k: lei[(k, z)] = None if (k, z) in lei else e["bid"]; st["lei_unjoined_" + c] += 1
print("unjoined LEI records", dict(st), flush=True)
nat = {}
for c, b in BUILDS.items():
    for line in scan(b):
        if '"src":"gleif"' in line or '"unresolved"' in line: continue
        e = json.loads(line)
        if e.get("kind") != "company" or not e.get("ids"): continue
        q = (key(c, e.get("name")), pc(e.get("postcode")))
        if lei.get(q): nat[q] = None if (q in nat and nat[q] != e["bid"]) else e["bid"]
    print("register", b, len(nat), flush=True)
W = Writer("resolve-lei-v1", ["links"]); st = collections.Counter()
for q, t in nat.items():
    f = lei[q]
    if not t or t == f: st["ambiguous"] += 1; continue
    st["joined_" + q[0][:2]] += 1
    l = {"from": f, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.93, "method": "country+legal_name+postcode",
         "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": q[0]}}
    W.put("links", f, l); W.put("links", t, l)
print("lei", dict(st), flush=True); W.close(dict(st))
