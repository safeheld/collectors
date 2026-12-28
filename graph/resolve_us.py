"""One US company, many state registers. A company formed in Delaware and registered in New York, Colorado and Oregon has a record
in each. Records are joined when the full legal name is identical and either the state of formation or the ZIP code is too, and
only one record in each register fits. The record in the state of formation leads. The motor carrier and health provider registers, which name officers
and owners, are joined to the register of the state they stand in: a state lets one company alone carry a full legal name, legal form included. Buckingham inference, labelled as such."""
import gzip, hashlib, json, os, re, sys, collections
import numpy as np
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from states import ST
CODES = set(ST.values()); REP = {"INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO", "LIMITED": "LTD"}
def state(x):
    x = " ".join(norm(x)); return x if x in CODES else ST.get(x)
def name(n):
    s = " ".join(REP.get(w, w) for w in norm(n)); s = re.sub(r"\bL L C\b", "LLC", s); s = re.sub(r"\bL L P\b", "LLP", s); s = re.sub(r"\bL P\b", "LP", s)
    return re.sub(r"^THE ", "", s)
DEAD = re.compile(r"inactive|dissol|terminat|forfeit|withdraw|merg|cancel|delinq|revok|void|expired|noncompl|retired|lapsed", re.I)
SRC = {"LEI": 0, "CO": 1, "CT": 2, "NY": 3, "OR": 4, "PA": 5, "TX": 6, "AK": 7, "EIN": 8, "DOT": 9, "CRD": 10, "CIK": 11, "CMS": 12, "VA": 13, "DC": 14, "IA": 15, "FMC": 16, "NPI": 17, "EPA": 18, "XCL": 19, "XHL": 20, "UEI": 21, "PPP": 22, "FDI": 23, "WAC": 24, "SBA": 25, "FL": 26, "ORG": 27, "TM": 28, "OWN": 29, "FCC": 30, "ODO": 31, "SFD": 32}
STREG = {SRC[x] for x in ("CO", "CT", "NY", "OR", "PA", "TX", "AK", "VA", "DC", "IA", "FL")}; SIDE = {"fmcsa-v1": "FMC", "nppes-v1": "NPI", "us-epa-waste-v1": "EPA", "us-excluded-v1": "XCL", "us-health-excluded-v1": "XHL", "uswho-v1": "UEI", "usppp-v1": "PPP", "usbank-v1": "FDI", "wacon-v1": "WAC", "ustm-v1": "TM", "usown-v1": "OWN", "usmore-v1": "OWN", "usresp-v1": "OWN", "uscity-v1": "OWN", "usmines-v1": "OWN", "usresp2-v1": "OWN", "usepasign-v1": "OWN", "usfrs-v1": "OWN", "uscalic-v1": "OWN", "ustax-v1": "OWN", "nylaw-v1": "OWN", "irs990-v1": "OWN", "fcc-v1": "FCC", "usloans-v1": "SBA", "epaorgs-v1": "ORG", "ussbs-v1": "UEI", **{f"usorg-v1-{i}": "ODO" for i in range(8)}, **{f"usorgx-v1-{i}": "ODO" for i in range(8)}}; FORMED = re.compile(r"\b(LLC|INC|CORP|LTD|LLP|LP|PLLC|PC|PLLP|PA|LLLP)$")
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
        if b in SIDE: src = SIDE[b]; f = f if b == "ustm-v1" else None   # a trademark owner says in which state it was formed: a state lets one company alone carry a full legal name
        if src not in SRC or b in SIDE and (e.get("one_person") or e.get("country") != "US"): continue
        at = str((src if SRC[src] in STREG else e.get("region") if b in SIDE else e.get("state")) or "").upper()[:2]; town = " ".join(norm(e.get("city"))) if e.get("city") else ""; home = at if SRC.get(src) not in STREG else str(e.get("state") or at).upper()[:2]; at = f if src == "TM" and f else at; form = FORMED.search(nm) and at in CODES
        z = re.sub(r"\D", "", e.get("postcode") or "")[:5]; bid = int(e["bid"][3:], 16); live = 0 if DEAD.search(str(e.get("status") or "")) else 1
        out.append((h64(f"{nm}|{f}") if f else 0, h64(f"{nm}|{z}") if len(z) == 5 else 0, bid, h64(f"{nm}|@{at}") if form and (SRC[src] in STREG or src in ("FMC", "NPI", "EPA", "UEI", "PPP", "FDI", "WAC", "SBA", "ORG", "TM", "OWN", "FCC", "ODO")) else 0, h64(f"{nm}|{home}|{town}") if form and home in CODES and town else 0, SRC[src], live, 1 if f == src else 0, int.from_bytes(hashlib.blake2b(nm.encode(), digest_size=1).digest(), "big") % PARTS))
    if not out: return None
    a = list(zip(*out)); a = [np.array(x, dtype=np.uint64) for x in a[:5]] + [np.array(x, dtype=np.uint8) for x in a[5:]]
    p = f"{TMP}/{b}-{i:03d}.npy"; q = np.zeros(len(a[0]), dtype=ROW)
    for n, x in zip(ROW.names, a): q[n] = x
    np.save(p, q); return p, a[2], a[5], (a[0] > 0).astype(np.int8) + (a[1] > 0) + (a[3] > 0) + (a[4] > 0)
PARTS = 6; TMP = "/tmp/resolve-us"; ROW = np.dtype([(x, np.uint64) for x in "AZBNC"] + [(x, np.uint8) for x in "SLHP"])   # every join is on the same name, so names are worked through one sixth at a time: the whole list no longer has to stand in memory
DRY = "count" in sys.argv   # count only, nothing written
def main():
    os.makedirs(TMP, exist_ok=True); files, parts = [], []
    with get_context("fork").Pool(4, maxtasksperchild=16) as pool:
        for r in pool.imap_unordered(scan, [(b, i) for b in ("us-v1", "fl-v1", "reg2-v1", "uk-v1", "usx-v1", "more-v1", "usfin-v1", "usfunds-v1", "uscare-v1", "us2-v1", "nyall-v1", *SIDE) for i in range(NS)]):
            if r: files.append(r[0]); parts.append(r[1:])
    B, S, full = (np.concatenate([p[k] for p in parts]) for k in range(3)); at = np.cumsum([0] + [len(p[0]) for p in parts]); del parts
    order = np.lexsort((-full, S, B)); first = np.ones(len(order), bool); b = B[order]; q = S[order]; first[1:] = (b[1:] != b[:-1]) | (q[1:] != q[:-1])   # one company named by two lists of the same kind under one number is one record: the fuller one
    keep = np.zeros(len(order), bool); keep[order[first]] = True; print("same record twice", int(len(keep) - keep.sum()), flush=True); del order, first, b, q, B, S, full
    st = collections.Counter(); W = None if DRY else Writer("resolve-us-v1", ["links"]); seen = time.strftime("%Y-%m-%d"); done = set()
    for part in range(PARTS):
        X = []
        for f, a, z in zip(files, at[:-1], at[1:]): x = np.load(f); X.append(x[keep[a:z] & (x["P"] == part)])
        X = np.concatenate(X); st["records"] += len(X); st["with formation state"] += int((X["A"] > 0).sum()); st["with ZIP"] += int((X["Z"] > 0).sum())
        join(X, W, st, seen, done); print("part", part + 1, "of", PARTS, len(X), "links", len(done), flush=True)
    st = {k: int(v) for k, v in st.items()}; print("us", st, flush=True); DRY or W.close(st)
def join(X, W, st, seen, done):
    A, Z, B, N, C, S, L, H = (np.array(X[n]) for n in "AZBNCSLH"); del X; LEAD = {}; pair = lambda x, y: int(x[3:], 16) << 64 | int(y[3:], 16)
    for K, meth, conf in ((A, "us_legal_name+formation_state", 0.93), (Z, "us_legal_name+zip", 0.88), (C, "us_legal_name+town+state", 0.88)):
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
                if x == lead or pair(x, lead) in done: continue
                done.add(pair(x, lead)); st["links_" + meth] += 1; LEAD.setdefault(j, one[0])
                for q in ("XCL", "XHL", "FMC", "NPI", "EPA", "UEI", "PPP", "FDI", "WAC", "SBA", "ORG", "TM", "OWN", "FCC", "ODO"): st[f"{q} placed by {meth}"] += int(S[j]) == SRC[q]
                l = {"from": x, "to": lead, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": meth, "ev": {"src": "buckingham-resolver", "seen": seen}}
                DRY or (W.put("links", x, l), W.put("links", lead, l))
    # carriers and health providers against the register of the state they stand in. The town, where both give one, is only counted: how often it agrees shows how sound the join is
    idx = np.nonzero(N)[0]; idx = idx[np.argsort(N[idx], kind="stable")]; k = N[idx]; cut = np.nonzero(np.diff(k))[0] + 1; reg = np.isin(S, list(STREG))
    for s, e in zip(np.concatenate([[0], cut]), np.concatenate([cut, [len(k)]])):
        if e - s < 2: continue
        js = [int(j) for j in idx[s:e]]; R = [j for j in js if reg[j]]; side = [j for j in js if not reg[j]]
        if len(R) > 1: R = [j for j in R if L[j]]
        if not side or not R: continue
        if len(R) != 1: st["state_register_ambiguous"] += 1; continue
        r = R[0]; by = collections.defaultdict(list)
        for j in side: by[int(S[j])].append(j)
        for q, xs in by.items():   # one record of each register: the one in the same town, else the only live one
            for f in (lambda j: C[j] and C[j] == C[r], lambda j: L[j]): xs = [j for j in xs if f(j)] or xs if len(xs) > 1 else xs
            if len(xs) != 1: st["state_register_side_ambiguous"] += 1; continue
            j = xs[0]; x = f"co_{int(B[j]):016x}"; same = bool(C[j]) and C[j] == C[r]; st["both_towns"] += bool(C[j] and C[r]); st["same_town"] += same; st[f"placed {q}"] += 1
            for t in dict.fromkeys((r, LEAD.get(r, r))):   # to the state record and to the record that leads the company, so that the company shows it whichever record is opened
                lead = f"co_{int(B[t]):016x}"
                if x == lead or pair(x, lead) in done or pair(lead, x) in done: continue
                done.add(pair(x, lead)); st["links_state_register"] += 1
                l = {"from": x, "to": lead, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.93 if same else 0.85, "method": "us_legal_name+state_register", "ev": {"src": "buckingham-resolver", "seen": seen}}
                if not DRY: W.put("links", x, l); W.put("links", lead, l)
if __name__ == "__main__": main()
