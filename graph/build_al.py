"""al-v1: Albania's companies, branches and offices, who runs them and who owns them, with percentages. Source: National Business Center (QKB), trade register, read by registers/al_register.py (list and official extracts), https://format.qkb.gov.al/kerko-per-subjekt/
Where the extract was read: administrators with their term and partners or shareholders with their percentage. Where only the list was read: the names stand together as "administrator, partner or shareholder", as the register shows them.
Never kept: addresses, telephone, e-mail. Prints counts only.   Usage: build_al.py [test] [folder with list-companies.jl.gz and extracts-*.jl.gz]"""
import collections, glob, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
URL = "https://format.qkb.gov.al/kerko-per-subjekt/"; st = collections.Counter(); ev = {"src": "al-qkb", "seen": DAY, "url": URL}; un = lambda b: [json.loads(x) for x in gzip.decompress(b).decode().split("\n") if x]
if ARGS: LIST = un(open(os.path.join(ARGS[0], "list-companies.jl.gz"), "rb").read()); EXT = [x for f in glob.glob(os.path.join(ARGS[0], "extracts-*.jl.gz")) for x in un(open(f, "rb").read())]
else: LIST = un(store.get("src/al/list-companies.jl.gz")); EXT = [x for f, _ in store.ls("src/al/") if "/extracts-" in f for x in un(store.get(f))]
E = {x["i"]: x for x in EXT}
FORM = {"SHPK": "Limited liability company (SHPK)", "SHA": "Joint-stock company (SHA)", "Dege/Zyre": "Branch or office of a foreign company", "SHBB": "Agricultural cooperation company (SHBB)"}; STAT = {"Aktiv": "Active", "Aprovuar": None, "Pezulluar": "Suspended", "Çregjistruar": "Removed from the register", "Cregjistruar": "Removed from the register", "Likuiduar": "In liquidation", "Ne likuidim": "In liquidation"}
ORGAL = re.compile(r"\b(SHPK|SH\.?P\.?K\.?|SHA|SH\.?A\.?|SRL|S\.?R\.?L\.?S?|SPA|S\.?P\.?A\.?|LTD|LIMITED|LLC|INC|GMBH|AG|B\.?V\.?|N\.?V\.?|S\.?A\.?|SARL|D\.?O\.?O\.?|SHOQERI\w*|KOMPANI\w*|BASHKIA|MINISTRI\w*|FONDACION\w*|OJF|DEGA|HOLDINGS?|GROUP|COMPANY|CORPORATION|A\.?S\.?|KFT|PLC|UNIVERSITET\w*|BANKA?|INVEST\w*|SHTET\w*)(?=\W|$)", re.I); key = lambda n: " ".join(sorted(norm(n))) or n.casefold(); W = writer("al-v1"); seen = set(); NM = collections.defaultdict(list)
for r in LIST: NM[" ".join(norm(r["n"]))].append(r["i"])
def who(n, i):
    if ORGAL.search(n) or re.search(r'["“”&\d]', n):
        k = " ".join(norm(n)); h = NM.get(k, [])
        if len(h) == 1 and h[0] != i: return company_bid("AL-NIPT", h[0]), "full_legal_name", 0.8
        x = company_bid("AL-NAME", k); W.put("entities", x, no({"bid": x, "kind": "company", "name": n.strip(' "'), "identity": "unresolved", "ev": ev})) if x not in seen else None; seen.add(x); return x, "name", 0.6
    x = person_bid(f"AL-LOCAL:{i}|{key(n)}")
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n.title() if n.isupper() else n, "method": "unresolved_local"})
    return x, "unresolved_local", 0.9
for r in LIST:
    i, e = r["i"], E.get(r["i"]); b = company_bid("AL-NIPT", i); s = (e or {}).get("s") or r["s"]; s = STAT.get(s, s); tn = r["tn"].strip(' "'); nm = r["n"].strip(' "')
    if not nm: st["no name"] += 1; continue
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trade_name": tn if tn and norm(tn) != norm(nm) else None, "ids": ["AL-NIPT:" + i], "country": "AL", "city": r["t"].title(), "legal_form": FORM.get(r["f"], r["f"]), "status": s, "founded": r["d"] if re.fullmatch(r"\d{4}-\d\d-\d\d", r["d"]) else None, "branch_note": "Branch or office in Albania of a company from abroad" if r["f"] == "Dege/Zyre" else None, "ev": ev}))
    W.put("ids", b, {"id": "AL-NIPT:" + i, "bid": b, "method": "official_id"}); st["companies and offices"] += 1; got = 0
    if e and (e["a"] or e["p"]):
        for a in e["a"]:
            if len(a["n"]) < 4 or a["n"][:1].isdigit(): continue
            x, m, cf = who(a["n"], i); got = 1; st["administrators"] += 1
            if x != b: link(W, {"type": "officer_of", "from": x, "to": b, "role": "Liquidator" if a.get("k") == "Lik" else "Representative" if a.get("k") == "Për" else "Administrator", "from_date": a.get("from"), "status": "active", "basis": "source_states", "conf": cf, "method": m, "ev": ev})
        for p in e["p"]:
            if len(p["n"]) < 4: continue
            x, m, cf = who(p["n"], i); pc = p.get("pc"); pc = pc if pc and 0 < pc <= 100 else None; big = pc is None or pc >= 25; got = 1; st["owners"] += 1; st["owners with a percentage"] += pc is not None
            if x != b: link(W, {"type": "controls" if big else "holds_shares", "from": x, "to": b, "role": "Sole owner" if pc and pc > 99.9 else "Partner or shareholder", "share_pct": pc if big else None, "pct": None if big else pc, "status": "active", "basis": "source_states", "conf": cf, "method": m, "ev": ev})
        st["companies read from the extract"] += 1; st["companies with an owner"] += bool(e["p"])
    else:
        for n in r["p"]:
            x, m, cf = who(n, i); got = 1; st["names from the list"] += 1
            if x != b: link(W, {"type": "officer_of", "from": x, "to": b, "role": "Administrator, partner or shareholder (the register's list does not say which)", "status": "active", "basis": "source_states", "conf": cf, "method": m, "ev": ev})
    st["companies with a named person"] += got
if not TEST and st["companies and offices"] < 60000: raise SystemExit("too few: nothing written")
W.close(dict(st))
