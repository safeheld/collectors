"""Last pass over the serving files: one name index instead of eight. Each of the eight parts of serve.py writes its own name files (names.{part}/{slot}), so a search
opened eight files for every start of a name. Here every piece of those files is gathered with the pieces the other parts hold under the same key and saved once, in one of
2,048 files chosen by the key's own fingerprint (names/{000..7ff}), so that no file grows with a crowded start of a name ("OOO", "THE"): the eight parts of one crowded
slot together passed 100 MB, more than one save may carry. A merged piece is all the lines the parts hold under the key, and it begins with the line {"split":n} if any part
had split that start, exactly as the reader expects. Nothing is dropped and no line is changed.
When all parts of this pass have finished, the version is marked as having one name index and the service then reads one file where it read eight.
Usage: serve_names_merge.py <job> <jobs>   (VER as for serve.py; run after every part of serve.py has finished; each job reads every name file and keeps its own share)"""
import gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from pack import entries, pack_marked
VER = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]; assert re.match(r"\d+$", VER); ROOT = f"src/serve/pack/{VER}"; JOB, JOBS = int(sys.argv[1]), int(sys.argv[2])
M = [json.loads(store.get(f"{ROOT}/meta.{n}.json") or b"null") for n in range(8)]
if not all(M): raise SystemExit(f"version {VER} is not complete: {[bool(m) for m in M]}")
have = {k for k, _ in store.ls(f"{ROOT}/")}   # only what is there is asked for
saved = pieces = lines = 0; big = 0; fails = []; FILES = 2048; LIMIT = 90_000_000
mine = {}   # output file -> {fingerprint: [the piece as each part holds it]}
for k in sorted(have):
    if not re.search(r"/names\.\d/[0-9a-f]{2}$", k): continue
    for m, z in entries(store.get(k)):
        f = (m >> 32) % FILES
        if f % JOBS == JOB: mine.setdefault(f, {}).setdefault(m, []).append(z)
for f in sorted(mine):
    out = {}
    for m, Z in mine[f].items():
        if len(Z) == 1: out[m] = Z[0]; continue   # held by one part only: kept as it is
        split, rest = None, []
        for z in Z:
            for l in gzip.decompress(z).decode().split("\n"):
                if not l: continue
                if l.startswith('{"split":'): split = l
                else: rest.append(l)
        lines += len(rest); out[m] = gzip.compress(("\n".join(([split] if split else []) + rest) + "\n").encode(), 6)
    b = pack_marked(out); pieces += len(out); big = max(big, len(b)); mine[f] = None
    if len(b) > LIMIT: raise SystemExit(f"a merged file would be {len(b)} bytes, more than one save may carry: nothing is marked as merged and the service goes on reading the eight parts")
    try: store.put(f"{ROOT}/names/{f:03x}", b); saved += 1
    except BaseException as e: fails.append(f); print("upload failed", f, type(e).__name__, str(e)[:100], flush=True)
# the index of second numbers (an LEI filed under a company's own number) is kept in eight parts too: the same merge, into 256 files (ids/{00..ff})
mine = {}; isaved = ipieces = 0
for k in sorted(have):
    if not re.search(r"/ids\.\d/[0-9a-f]$", k): continue
    for m, z in entries(store.get(k)):
        f = (m >> 32) % 256
        if f % JOBS == JOB: mine.setdefault(f, {}).setdefault(m, []).append(z)
for f in sorted(mine):
    out = {m: Z[0] if len(Z) == 1 else gzip.compress(("\n".join(l for z in Z for l in gzip.decompress(z).decode().split("\n") if l) + "\n").encode(), 6) for m, Z in mine[f].items()}
    b = pack_marked(out); ipieces += len(out); big = max(big, len(b)); mine[f] = None
    if len(b) > LIMIT: raise SystemExit(f"a merged file would be {len(b)} bytes, more than one save may carry: nothing is marked as merged")
    try: store.put(f"{ROOT}/ids/{f:02x}", b); isaved += 1
    except BaseException as e: fails.append(f); print("upload failed ids", f, type(e).__name__, str(e)[:100], flush=True)
print("packs saved", saved, "pieces", pieces, "lines merged", lines, "number files saved", isaved, "pieces", ipieces, "largest MB", round(big / 1e6, 1), "failed", len(fails), flush=True)
if fails: raise SystemExit(f"{len(fails)} packs failed to upload")
store.put(f"{ROOT}/names-merged.{JOB}.json", json.dumps({"jobs": JOBS, "packs": saved, "pieces": pieces, "ids": True, "id_packs": isaved, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
