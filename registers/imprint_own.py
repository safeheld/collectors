"""Websites of German, Austrian and Swiss companies that we hold from registers, purchasing notices and open maps, for imprint_fetch.py: only where the name shows a company (GmbH, AG, KG and so on) or a register number is held.
Their legal notice is found through the link on the front page. Output src/names/imprint/urls/<part>/99.jl.gz. Prints counts only."""
import collections, gzip, hashlib, json, os, re, sys
from multiprocessing import get_context
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")]
from core import *
from build_sites import site
FORM = re.compile(r"(?i)\b(gmbh|ag|se|kg|ohg|ug|eg|mbh|ggmbh|kgaa|gesmbh|aktiengesellschaft|genossenschaft|sa|sàrl|sagl)\b")
def read(t):
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []
    for x in gzip.decompress(d).decode().split("\n") if d else []:
        if '"website"' not in x or '"kind":"company"' not in x or not re.search(r'"country":"(?:DE|AT|CH|LI)', x): continue
        e = json.loads(x)
        if not (e.get("ids") or FORM.search(e.get("name") or "")): continue
        for u in e["website"] if isinstance(e.get("website"), list) else [e.get("website")]:
            s = site(u)
            if s: out.append(s)
    return b, out
if __name__ == "__main__":
    B = [b for b in sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}) if b != "imprint-v1"]; S, C = set(), collections.Counter()
    with get_context("fork").Pool(4) as pool:
        for b, L in pool.imap_unordered(read, [(b, i) for b in B for i in range(NS)], chunksize=8): S.update(L); C[b] += len(L)
    print("websites", len(S), "from", C.most_common(12), flush=True); assert len(S) > 20_000
    O = collections.defaultdict(list)
    for d in sorted(S): O[int(hashlib.sha1(d.encode()).hexdigest()[:8], 16) % 64].append(json.dumps([d, d if d.count(".") > 1 else "www." + d, None]))
    for k in range(64): store.put(f"src/names/imprint/urls/{k:02d}/99.jl.gz", gzip.compress("\n".join(O[k]).encode()))
