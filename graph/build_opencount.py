"""Count only, writes nothing: how many of the businesses held are open and how many are closed, by what each register itself says.
Reads 16 of the 256 parts (records are spread evenly by a hash, so the shares hold) and multiplies up. Prints counts only."""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
from multiprocessing import get_context
LISTED = ("usorg-", "usorgx-", "places", "pdlorg-", "krnps-", "catm-", "ustm-", "krshops-", "mxshops-", "ukfood-", "krins-", "fsq-", "udyam-", "coshops-", "ffi-")
END = re.compile(r"(?i)dissol|clos|ceas|inactiv|not active|deregist|de-regist|removed|struck|strike|cancel|terminat|revok|forfeit|liquid|wound|winding|bankrup|insolv|expired|withdrawn|merged|merger|convert|void|delinq|defunct|ended|radi[eé]|cess[eé]|baixad|inapta|nula|suspens|cancelad|extin[tcg]|disuel|baja|inactiva|gel[oö]scht|erloschen|aufgel|zlikwid|wykre|vymaz|zanik|ликвид|прекра|исключ|недейств|注销|吊销|廃|閉鎖|afregist|oph[øo]rt|slettet|avregist|likvid|l[oõ]petat|kustutat|dead|not in good|historic")
OPEN = re.compile(r"(?i)activ|open|live|regist|good standing|existing|exists|current|ativa|vigent|действ|存续|在业|normal|in business|trading|enregist|en activit|incorporat|compliance|ok\b")
builds = [b for b in json.loads(store.get("src/serve/meta4.0.json"))["builds"]]
def part(i):
    A = {}
    for b in builds:
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        if not d: continue
        own = b.startswith(LISTED)
        for l in gzip.decompress(d).decode().split("\n"):
            if not l: continue
            try: e = json.loads(l)
            except ValueError: continue
            k = e.get("bid") or ""
            if k[:3] != "co_" or e.get("historic"): continue
            un = e.get("identity") == "unresolved"
            if un and not own: continue
            s = str(e.get("status") or "").strip(); c = str(e.get("country") or "")[:2].upper(); end = e.get("ended") or e.get("closed") or e.get("dissolved") or e.get("closed_on")
            v = "closed" if end or (s and END.search(s)) else "open" if s and OPEN.search(s) else "other" if s else "none"
            g = "one-person" if e.get("one_person") else "list" if un else "register"; o = A.get(k); R = {"none": 0, "other": 1, "closed": 2, "open": 3}
            G = {"list": 0, "register": 1, "one-person": 2}
            if o is None: A[k] = [g, v, c, s[:40]]
            else:
                if G[g] > G[o[0]]: o[0] = g
                if R[v] > R[o[1]]: o[1], o[3] = v, s[:40]   # an open record in any register wins
                if not o[2]: o[2] = c
    t, cc, w = collections.Counter(), collections.Counter(), collections.Counter()
    for g, v, c, s in A.values(): t[(g, v)] += 1; cc[(c, g, v)] += 1; w[(v, s)] += 1
    return t, cc, w
if __name__ == "__main__":
    P = list(range(3, 256, 16)); T, C, S = collections.Counter(), collections.Counter(), collections.Counter(); m = 256 / len(P)
    with get_context("fork").Pool(3) as p:
        for t, c, w in p.imap_unordered(part, P): T.update(t); C.update(c); S.update(w); print("part read", flush=True)
    for k, v in sorted(T.items()): print("KIND", k, round(v * m))
    for v in ("closed", "open", "other"): print("WORDS", v, [(s, round(n * m)) for (q, s), n in S.most_common(4000) if q == v][:45])
    by = collections.defaultdict(collections.Counter)
    for (c, g, v), n in C.items(): by[c][g[:3] + " " + v] += round(n * m)
    for c, x in sorted(by.items(), key=lambda q: -sum(q[1].values()))[:45]: print("LAND", c, dict(x))
