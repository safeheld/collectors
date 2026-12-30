"""Count only, writes nothing: French companies whose president, manager or general partner is another company, and that have no owner on our record."""
import collections, gzip, json, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import store, NS
RUN = re.compile(r"president|chairman|g[ée]rant|general partner|komplement|managing (director|partner|company|member)|^manager", re.I); NOT = re.compile(r"audit|secretary|deputy|vice|supervis|liquidat|commissaire|board member", re.I)
st = collections.Counter(); roots = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if "/links/000" in k}); print(len(roots), "builds", flush=True)
W = 24
for i in range(0, NS, W):
    run, own = {}, set()
    for r in roots:
        d = store.get(f"src/graph/{r}/links/{i:03d}.jl.gz")
        if not d: continue
        for l in gzip.decompress(d).decode().split("\n"):
            if '"officer_of"' in l and '"from":"co_' in l.replace('": "', '":"'):
                e = json.loads(l)
                if e.get("status") not in ("ended", "historic") and RUN.search(e.get("role") or "") and not NOT.search(e.get("role") or ""): run.setdefault(e["to"], (r, e["from"]))
            elif '"parent_of"' in l or '"controls"' in l or '"beneficial_owner_of"' in l or '"holds_shares"' in l: own.add(json.loads(l)["to"])
    st["run by a company"] += len(run); st["of these with no owner on record"] += len(set(run) - own)
    for b, (r, _) in run.items():
        if b not in own: st["build " + r] += 1
    print(i, dict(st.most_common(3)), flush=True)
print("scaled to all", {k: v * W for k, v in st.most_common(14)}, flush=True)
