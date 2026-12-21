"""Merge the same company held by several sources into one search result.
Reads same_as links made on official numbers (LEI registry number, country + registration number, official ID
cross-references), groups them (union-find), and rewrites the name index so each entry carries its group's canonical
ID ("g"): the national register record where there is one. Output: src/serve/names/{pre}.m.jl.gz (merged parts)."""
import gzip, json, os, sys, collections
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
STRONG = {"lei_registry_number", "country+registration_number", "country+registry_number", "official_id_crossref"}
par, score, seen = {}, collections.Counter(), set()
def find(x):
    while par.get(x, x) != x: par[x] = par.get(par[x], par[x]); x = par[x]
    return x
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: par[ra] = rb
# only these builds write same_as links; reading the rest wastes the job's time
SAME_AS_BUILDS = {"uk-v1", "uk-hmrc-v1", "resolve-v1", "resolve-people-v1", "resolve-foreign-v1"}
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3} & SAME_AS_BUILDS)
JOB, JOBS = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
st = collections.Counter()
for b in builds:
    for i in range(NS):
        try: t = gzip.decompress(store.get(f"src/graph/{b}/links/{i:03d}.jl.gz")).decode()
        except BaseException: continue
        for line in t.strip("\n").split("\n"):
            if '"same_as"' not in line: continue
            try: l = json.loads(line)
            except ValueError: continue
            if l.get("method") not in STRONG or not l.get("from") or not l.get("to"): continue
            union(l["from"], l["to"]); seen.update((l["from"], l["to"])); st["links"] += 1
            # the national register record (the "to" end of a registration-number join) leads the group
            score[l["to"]] += 2 if l["method"] in ("lei_registry_number", "country+registration_number") else 1
    print("same_as read", b, dict(st), flush=True)
groups = collections.defaultdict(list)
for x in seen: groups[find(x)].append(x)   # every member, roots included
canon = {}
for root, members in groups.items():
    lead = max(members, key=lambda m: (score[m], m))
    for m in members: canon[m] = lead
print("groups", len(groups), "members", len(canon), flush=True)
pres = sorted({k.split("/")[-1].split(".")[0] for k, _ in store.ls("src/serve/names/")})[JOB::JOBS]
def one(pre):
    out = []
    texts = []
    for part in tuple(f"{pre}.{j}.jl.gz" for j in range(4)) + (f"{pre}.jl.gz",):
        if part == f"{pre}.jl.gz" and texts: break      # the single-file index is only a fallback for older runs
        try: texts.append(gzip.decompress(store.get(f"src/serve/names/{part}")).decode())
        except BaseException: continue
    for t in texts:
        for line in t.strip("\n").split("\n"):
            if not line: continue
            try: r = json.loads(line)
            except ValueError: continue
            if r.get("b") in canon: r["g"] = canon[r["b"]]
            out.append(json.dumps(r, ensure_ascii=False, separators=(",", ":")))
    # write in chunks that stay well under the storage upload limit: {pre}.m0.jl.gz, {pre}.m1.jl.gz, ...
    chunks, cur, size = [], [], 0
    for line in out:
        cur.append(line); size += len(line) + 1
        if size > 300_000_000: chunks.append(cur); cur, size = [], 0
    if cur: chunks.append(cur)
    for n, c in enumerate(chunks):
        data = gzip.compress(("\n".join(c) + "\n").encode())
        for t in range(6):
            try: store.put(f"src/serve/names/{pre}.m{n}.jl.gz", data); break
            except SystemExit:
                if t == 5: raise
                __import__("time").sleep(30)
    return len(out)
with ThreadPoolExecutor(4) as ex: total = sum(ex.map(one, pres))
store.put(f"src/serve/canon_meta{'' if JOBS == 1 else '.' + str(JOB)}.json", json.dumps({"groups": len(groups), "members": len(canon), "name_entries": total}).encode())
print("names rewritten", len(pres), "entries", total, flush=True)
