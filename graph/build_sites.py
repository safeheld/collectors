"""Which company states a web address as its own in an official register: address -> company. Read when a website is checked.
Addresses given by more than 20 companies (social networks, web builders, accountants) are left out. Prints counts only."""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
SKIP = re.compile(r"(^|\.)(facebook|instagram|linkedin|twitter|x|youtube|gmail|hotmail|outlook|yahoo|google|wixsite|wordpress|blogspot|linktr|tiktok|whatsapp|sites|business)\.(com|ee|site|net)$")
def site(u):
    m = re.match(r"\s*(?:https?:?/{0,2})?(?:www\d?\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,24})(?=$|[/?#:\s,;])", str(u or "").lower()); return m[1] if m and not SKIP.search(m[1]) else None
def read(t):
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"website"' not in x or '"kind":"company"' not in x: continue
        e = json.loads(x)
        for u in e["website"] if isinstance(e.get("website"), list) else [e.get("website")]:
            s = site(u)
            if s: out.append((s, e["bid"], e.get("name"), e.get("country"), 0 if re.search(r"dissol|closed|removed|ceased|terminat", str(e.get("status") or "").lower()) else 1, (e.get("ev") or {}).get("src")))
    return b, out
if __name__ == "__main__":
    B = [b for b in sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}) if store.get(f"src/graph/{b}/entities/000.jl.gz")]
    S = collections.defaultdict(dict); C = collections.Counter()
    with get_context("fork").Pool(4) as pool:
        for b, L in pool.imap_unordered(read, [(b, i) for b in B for i in range(NS)], chunksize=8):
            for s, *r in L: S[s][r[0]] = r; C[b] += 1
    out = collections.defaultdict(dict); wide = 0
    for s, R in S.items():
        if len(R) > 20: wide += 1; continue
        out[h16(s)[:2]][s] = sorted(R.values(), key=lambda r: -r[3])[:6]
    print("addresses", len(S), "left out as shared", wide, "from", C.most_common(12), flush=True); assert len(S) > 1000
    for k in range(256): store.put(f"src/sites/own/{k:02x}.json.gz", gzip.compress(json.dumps(out.get(f"{k:02x}") or {}, ensure_ascii=False, separators=(",", ":")).encode()))
    store.put("src/sites/own/meta.json", json.dumps({"built": time.strftime("%Y-%m-%d"), "addresses": len(S)}).encode())
