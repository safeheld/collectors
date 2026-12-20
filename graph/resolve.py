"""Cross-dataset entity resolution. Joins records with no official ID (foreign buyers in trade data, foreign owners named
without a registry number) to registered companies when exactly one registered company in the same country has the same
cleaned legal name. Output: probable same_as links (Buckingham inference, evidence attached), never silent merges."""
import gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "SAS", "SL", "GMBH", "BV", "CO", "CORP", "CORPORATION", "SRL", "SPA", "AG", "NV", "DE", "CV",
       "THE", "PLC", "LLP", "AB", "AS", "OY", "SARL", "LTDA", "PTY", "KG", "SE", "BVBA", "SPRL", "SOCIEDAD", "ANONIMA", "COMPANY", "INCORPORATED"}
def key(c, n):
    w = [x for x in norm(n) if x not in SUF]
    return f"{c}|{' '.join(w)}" if c and len(w) >= 1 and len(" ".join(w)) >= 4 else None
reg, todo = {}, []
for b in ("uk-v1", "fr-v1"):
    for i in range(NS):
        try: t = gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
        except BaseException: continue
        for line in t.strip("\n").split("\n"):
            try: e = json.loads(line)
            except ValueError: continue
            if e.get("kind") != "company": continue
            ids = e.get("ids") or []
            if e.get("identity") == "unresolved": todo.append((e["bid"], e.get("country"), e.get("name"), b)); continue
            if not ids: continue
            k = key((e.get("country") or "")[:2].upper(), e.get("name"))
            if k: reg[k] = None if (k in reg and reg[k] != e["bid"]) else e["bid"]
    print("registered names", len(reg), "to resolve", len(todo), flush=True)
for i in range(NS):
    try: t = gzip.decompress(store.get(f"src/graph/co-trade-v1/entities/{i:03d}.jl.gz")).decode()
    except BaseException: continue
    for line in t.strip("\n").split("\n"):
        try: e = json.loads(line)
        except ValueError: continue
        if e.get("identity") == "unresolved": todo.append((e["bid"], e.get("country"), e.get("name"), "co-trade-v1"))
print("to resolve incl. trade buyers", len(todo), flush=True)
W = Writer("resolve-v1", ["links"]); st = collections.Counter()
for bid, c, n, src in todo:
    k = key((c or "")[:2].upper(), n)
    if not k: st["no_key"] += 1; continue
    tgt = reg.get(k, "missing")
    if tgt == "missing": st["no_match"] += 1; continue
    if tgt is None: st["ambiguous"] += 1; continue
    if tgt == bid: continue
    st["matched_" + src] += 1
    l = {"from": bid, "to": tgt, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.8,
         "method": "country+exact_legal_name_unique", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": k}}
    W.put("links", bid, l); W.put("links", tgt, l)
W.close(dict(st))

# Pass 2: the same person across countries. A UK owner (PSC) and a French officer are linked when they share every name word
# and the same birth month, and that combination is unique on both sides. Probable only: shown as a Buckingham match.
TITLES = {"MR", "MRS", "MS", "MISS", "DR", "SIR", "LORD", "LADY", "DAME", "M", "MME", "MLLE"}
def pkey(name, birth):
    w = sorted(set(x for x in norm(name) if x not in TITLES and len(x) > 1))
    return f"{' '.join(w)}|{birth}" if len(w) >= 2 and birth and len(birth) == 7 else None
side = {"uk-v1": {}, "fr-v1": {}}
for b in side:
    for i in range(NS):
        try: t = gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
        except BaseException: continue
        for line in t.strip("\n").split("\n"):
            try: e = json.loads(line)
            except ValueError: continue
            if e.get("kind") != "person": continue
            k = pkey(e.get("name"), e.get("birth"))
            if k: side[b][k] = None if (k in side[b] and side[b][k] != e["bid"]) else e["bid"]
    print("people keys", b, len(side[b]), flush=True)
P = Writer("resolve-people-v1", ["links"]); ps = collections.Counter()
for k, ub in side["uk-v1"].items():
    fb = side["fr-v1"].get(k, "missing")
    if fb == "missing": continue
    if ub is None or fb is None: ps["ambiguous"] += 1; continue
    ps["matched"] += 1
    l = {"from": ub, "to": fb, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.75,
         "method": "all_name_words+birth_month_unique", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d")}}
    P.put("links", ub, l); P.put("links", fb, l)
P.close(dict(ps))
