"""Companies formed on the same day at the same address with no owner in common on record: a pattern investigators find in networks of front
companies. Addresses that hold more than 60 live companies (formation agents, accountants, serviced offices) are left out, because strangers
meet there every day. Companies that share an owner or a distinctive name are left out too: that is an ordinary group. Worked out by Buckingham
from the registers' own addresses and dates. Prints counts only."""
import collections, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
DAY = time.strftime("%Y-%m-%d"); BUILDS = ("uk-v1", "fr-v1", "ee-v1", "lv-v1", "dk-v1", "cz-v1", "sk-v1", "au-v1", "ch-v1", "pl-v1", "ro-v1", "us-v1", "reg2-v1", "cysi-v1"); CAP = 60
DEAD = ("dissol", "struck", "closed", "cancel", "liquid", "ceased", "deleted", "removed", "radi", "inactive", "bankrupt", "merged", "forfeit", "revoked", "withdrawn", "terminat")
NEED = set(); PLAIN = set("LIMITED LTD LLP PLC THE AND OF UK COMPANY HOLDINGS HOLDING GROUP PROPERTIES PROPERTY INVESTMENTS SERVICES MANAGEMENT INTERNATIONAL SARL SAS SCI SA EURL APS AS SRO SPOL SIA OU INC LLC CORP GMBH AG SP ZOO".split())
def lines(b, kind, i):
    d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
def iso(x):   # both 2024-03-05 and 05/03/2024 are written in registers
    x = str(x or "")[:10]; m = re.match(r"(\d\d)/(\d\d)/(\d{4})$", x); return f"{m[3]}-{m[2]}-{m[1]}" if m else x
def where(t):
    b, i = t; out = []
    for x in lines(b, "entities", i):
        if '"kind":"company"' not in x or '"address"' not in x or '"founded"' not in x: continue
        e = json.loads(x); a, d, p = " ".join(norm(e.get("address"))), iso(e.get("founded")), "".join(norm(e.get("postcode")))
        if len(d) != 10 or d < "1990" or len(a) < 6 or not re.search(r"\d", a) and b != "uk-v1" or not (p or e.get("city")) or any(w in str(e.get("status") or "").lower() for w in DEAD): continue
        out.append((h16(f"{e.get('country')}|{a}|{p or ' '.join(norm(e.get('city')))}"), d, e["bid"], e.get("name") or ""))
    return b, out
def owners(t):
    b, i = t; out = []
    for x in lines(b, "links", i):
        p = x.find('"to":"co_')
        if p < 0 or x[p + 6:p + 25] not in NEED or not any(k in x for k in ('"controls"', '"beneficial_owner_of"', '"officer_of"', '"holds_shares"', '"parent_of"')): continue
        l = json.loads(x)
        if shard(l["to"]) == i: out.append((l["to"], l["from"]))
    return out
def main():
    ctx = get_context("fork"); st = collections.Counter(); have = [b for b in BUILDS if store.get(f"src/graph/{b}/meta.json")]; W = Writer("address-v1", ["links"]); W.allow_shrink = True
    for b in have:   # one register at a time: an address and a date only mean something inside one country
        at = collections.Counter(); G = collections.defaultdict(list); n = 0; NEED.clear()
        with ctx.Pool(4) as pool:
            for _, L in pool.imap_unordered(where, [(b, i) for i in range(NS)]):
                for a, d, c, nm in L: at[a] += 1; G[a, d].append((c, nm)); n += 1
        G = {k: v for k, v in G.items() if 2 <= len(v) <= 12 and at[k[0]] <= CAP}; NEED.update(c for v in G.values() for c, _ in v); own = collections.defaultdict(set)
        with ctx.Pool(4) as pool:
            for L in pool.imap_unordered(owners, [(b, i) for i in range(NS)]):
                for c, o in L: own[c].add(o)
        word = lambda nm: {w for w in norm(nm) if len(w) > 2 and w not in PLAIN}; hit = set()
        for (a, d), v in G.items():
            for c, nm in v:
                o = [(x, xn) for x, xn in v if x != c and own.get(c) and own.get(x) and not own[c] & own[x] and x not in own[c] and c not in own[x] and not word(nm) & word(xn)]
                for x, xn in o[:5]: W.put("links", c, {"from": c, "to": x, "type": "formed_together", "to_name": xn, "from_date": d, "companies_at_address": at[a], "formed_here_that_day": len(v), "basis": "buckingham_infers", "conf": 0.8, "method": "same_address+same_day", "ev": {"src": "buckingham-address", "seen": DAY}}); st["links"] += 1
                if o: hit.add(c)
        st["companies"] += n; st["marked"] += len(hit); print(b, "live companies with address and date", n, "in same-day groups", len(NEED), "marked", len(hit), flush=True)
    print("address", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
