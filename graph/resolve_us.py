"""One US company, many state registers. A company formed in Delaware and registered in New York, Colorado and Oregon has a record
in each. Records are joined when the full legal name is identical and either the state of formation or the ZIP code is too, and
only one record in each register fits. The record in the state of formation leads. Buckingham inference, labelled as such."""
import gzip, hashlib, json, os, re, sys, collections
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
ST = dict(zip("ALABAMA ALASKA ARIZONA ARKANSAS CALIFORNIA COLORADO CONNECTICUT DELAWARE FLORIDA GEORGIA HAWAII IDAHO ILLINOIS INDIANA IOWA KANSAS KENTUCKY LOUISIANA MAINE MARYLAND MASSACHUSETTS MICHIGAN MINNESOTA MISSISSIPPI MISSOURI MONTANA NEBRASKA NEVADA OHIO OKLAHOMA OREGON PENNSYLVANIA TENNESSEE TEXAS UTAH VERMONT VIRGINIA WASHINGTON WISCONSIN WYOMING".split(),
              "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV OH OK OR PA TN TX UT VT VA WA WI WY".split()))
ST.update({"NEW YORK": "NY", "NEW JERSEY": "NJ", "NEW MEXICO": "NM", "NEW HAMPSHIRE": "NH", "NORTH CAROLINA": "NC", "SOUTH CAROLINA": "SC", "NORTH DAKOTA": "ND", "SOUTH DAKOTA": "SD", "RHODE ISLAND": "RI", "WEST VIRGINIA": "WV", "DISTRICT OF COLUMBIA": "DC", "WASHINGTON D C": "DC"})
CODES = set(ST.values()); REP = {"INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO", "LIMITED": "LTD"}
def state(x):
    x = " ".join(norm(x)); return x if x in CODES else ST.get(x)
def name(n):
    s = " ".join(REP.get(w, w) for w in norm(n)); s = re.sub(r"\bL L C\b", "LLC", s); s = re.sub(r"\bL L P\b", "LLP", s); s = re.sub(r"\bL P\b", "LP", s)
    return re.sub(r"^THE ", "", s)
DEAD = re.compile(r"inactive|dissol|terminat|forfeit|withdraw|merg|cancel|delinq|revok|void|expired|noncompl|retired|lapsed", re.I)
SRC = {"LEI": 0, "CO": 1, "CT": 2, "NY": 3, "OR": 4, "PA": 5, "TX": 6, "AK": 7, "EIN": 8, "DOT": 9, "CRD": 10, "CIK": 11, "CMS": 12, "VA": 13, "DC": 14}
h64 = lambda s: int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")
def scan(t):
    b, i = t; out = []
    d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if b == "uk-v1" and ('"src":"gleif"' not in line or '"country":"US' not in line): continue
        if not line: continue
        e = json.loads(line)
        if e.get("kind") != "company": continue
        nm = name(e.get("name"))
        if len(nm) < 5: continue
        if b == "uk-v1": src = "LEI"; f = e["country"][3:] if e["country"][3:] in CODES else None
        else: src = e.get("region"); f = state(e.get("formed_in"))
        if src not in SRC: continue
        z = re.sub(r"\D", "", e.get("postcode") or "")[:5]; bid = int(e["bid"][3:], 16); live = 0 if DEAD.search(str(e.get("status") or "")) else 1
        out.append((h64(f"{nm}|{f}") if f else 0, h64(f"{nm}|{z}") if len(z) == 5 else 0, bid, SRC[src], live, 1 if f == src else 0))
    if not out: return None
    a = list(zip(*out)); return tuple(np.array(x, dtype=np.uint64) for x in a[:3]) + tuple(np.array(x, dtype=np.uint8) for x in a[3:])
def main():
    parts = []
    with get_context("fork").Pool(4, maxtasksperchild=16) as pool:
        for n, r in enumerate(pool.imap_unordered(scan, [(b, i) for b in ("us-v1", "reg2-v1", "uk-v1", "usx-v1", "more-v1", "usfin-v1", "uscare-v1") for i in range(NS)])):
            if r: parts.append(r)
    A, Z, B, S, L, H = (np.concatenate([p[k] for p in parts]) for k in range(6)); del parts
    print("records", len(B), "with formation state", int((A > 0).sum()), "with ZIP", int((Z > 0).sum()), flush=True)
    W = Writer("resolve-us-v1", ["links"]); st = collections.Counter(); seen = time.strftime("%Y-%m-%d"); done = set()
    for K, meth, conf in ((A, "us_legal_name+formation_state", 0.93), (Z, "us_legal_name+zip", 0.88)):
        idx = np.nonzero(K)[0]; idx = idx[np.argsort(K[idx], kind="stable")]; k = K[idx]
        cut = np.nonzero(np.diff(k))[0] + 1; starts = np.concatenate([[0], cut]); ends = np.concatenate([cut, [len(k)]])
        for s, e in zip(starts[ends - starts > 1], ends[ends - starts > 1]):
            by = collections.defaultdict(list)
            for j in idx[s:e]: by[int(S[j])].append(int(j))
            one = []
            for src, js in by.items():   # one record per register, or the only live one
                if len(js) > 1: js = [j for j in js if L[j]]
                if len(js) == 1: one.append(js[0])
                else: st["register_ambiguous"] += 1
            if len(one) < 2: continue
            one.sort(key=lambda j: (-int(H[j]), int(S[j]), -int(L[j]))); lead = f"co_{int(B[one[0]]):016x}"; st["groups_" + meth] += 1
            for j in one[1:]:
                x = f"co_{int(B[j]):016x}"
                if x == lead or (x, lead) in done: continue
                done.add((x, lead)); st["links_" + meth] += 1
                l = {"from": x, "to": lead, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": meth, "ev": {"src": "buckingham-resolver", "seen": seen}}
                W.put("links", x, l); W.put("links", lead, l)
    print("us", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
