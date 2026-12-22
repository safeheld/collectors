"""Serving layer: re-partitions every graph build into 65,536 small files (by the first four hex characters of the permanent
ID) so one company and its links are read in a fraction of a second, and writes the name index with each record's company
group. Output: src/serve/{entities4|links4}/{wxyz}.jl.gz and src/serve/names3/{first 3 characters}.{job}.jl.gz
Usage: serve.py <job> <jobs>"""
import gzip, os, sys, time, json, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import groups
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3})
have = {k for k, _ in store.ls("src/graph/")}
JOB, JOBS = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
print("builds", builds, flush=True)
canon = groups.load()
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "AG", "PLC", "NV", "BV", "AB", "ASA", "AS", "OY", "OYJ", "SE", "SPA", "CORP", "CORPORATION", "CO", "COMPANY", "GROUP", "HOLDINGS", "HOLDING"}
LEAD = {"THE", "AKTIEBOLAGET", "AKTIEBOLAG", "AB", "AS", "SOCIETE", "SA", "SAS", "SARL", "PT", "OOO", "OAO", "ZAO", "AO", "PAO", "PJSC", "JSC", "KABUSHIKI", "KAISHA", "KK", "GMBH", "NV", "BV", "OY", "FIRMA", "STE", "ETS"}
fails, n = [], 0; gate = threading.Semaphore(64)   # bounded queue: a slow upload never piles the graph up in memory
def up(o, lines):
    try: store.put(o, gzip.compress(("\n".join(lines) + "\n").encode(), 6))
    except BaseException as e: fails.append(o); print("upload failed", o, type(e).__name__, flush=True)
    finally: gate.release()
NAMEDIR = "/tmp/names"; os.makedirs(NAMEDIR, exist_ok=True); nbuf, nsize = {}, 0
def flush_names():
    global nsize
    for k, v in nbuf.items():
        with open(f"{NAMEDIR}/{k}.jl", "a") as f: f.write("".join(v))
    nbuf.clear(); nsize = 0
def name_out(e):
    global nsize
    if e.get("name_en") and e.get("name_en") != e.get("name"): name_out({**e, "name": e["name_en"], "name_en": None})   # also the English name (e.g. Japanese companies)
    w = norm(e.get("name"))
    if not w or e.get("kind") not in ("company", "person", "regulator", "registration"): return
    if w[-3:] == ["P", "L", "C"]: w = w[:-3] + ["PLC"]
    j = "".join(w); keys = {j[:3]} if len(j) >= 3 else {j} if len(j) == 2 else set()
    short = "".join(x for x in w if x not in SUF)
    if len(short) == 2: keys.add(short)                       # "BP" finds BP PLC
    k = 0
    while k < len(w) - 1 and w[k] in LEAD: k += 1
    if k and len("".join(w[k:])) >= 3: keys.add("".join(w[k:])[:3])   # "Volvo" finds Aktiebolaget Volvo, "Boeing" finds The Boeing Company
    if not keys: return
    r = {"b": e["bid"], "n": e.get("name"), "c": (e.get("country") or "")[:2] or None if "-" in (e.get("country") or "") else e.get("country"), "k": e.get("kind")}
    if e["bid"] in canon: r["g"] = canon[e["bid"]]
    w = groups.KIDS[e["bid"]] + (200 if e.get("tickers") else 0)   # group size, and a stock market listing, put the main company first
    if w: r["w"] = w
    line = json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n"
    for k in keys: nbuf.setdefault(k, []).append(line); nsize += len(line)
    if nsize > 400_000_000: flush_names()
alias = {}
with ThreadPoolExecutor(16) as ex:
    for i in range(JOB, NS, JOBS):
        for kind in ("entities", "links"):
            buckets, cnt = {}, {}
            for b in builds:
                p = f"src/graph/{b}/{kind}/{i:03d}.jl.gz"
                if p not in have: continue
                d = store.get(p)
                if d is None: raise SystemExit("listed but missing: " + p)
                for line in gzip.decompress(d).decode().split("\n"):
                    if not line: continue
                    try: obj = json.loads(line)
                    except ValueError: continue
                    if b == "ro-v1" and kind == "entities" and obj.get("status") not in (None, "Active", "Struck off"): obj.pop("status"); line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))   # status codes whose meaning is not confirmed are not shown
                    if kind == "entities": keys = {obj["bid"][3:7]}; name_out(obj)
                    else:   # under every end in this shard; a hub (a formation agent, a nominee owner) keeps its first 4,000 so one record never slows its neighbours
                        keys = set()
                        for x in {obj.get("from"), obj.get("to"), *(obj.get("candidates") or [])} - {None}:
                            if not x or shard(x) != i: continue
                            cnt[x] = cnt.get(x, 0) + 1
                            if cnt[x] <= 4000 or obj.get("type") in ("same_as", "sanctioned_as", "accounts", "ultimate_parent_of"): keys.add(x[3:7])
                    for k in keys: buckets.setdefault(k, []).append(line)
            for k, lines in buckets.items(): gate.acquire(); ex.submit(up, f"src/serve/{kind}4/{k}.jl.gz", lines); n += 1
        for b in builds:   # official numbers that lead to a record filed under another number (an LEI to the UK company that holds it)
            p = f"src/graph/{b}/ids/{i:03d}.jl.gz"
            if p not in have: continue
            for line in gzip.decompress(store.get(p)).decode().split("\n"):
                if not line: continue
                try: r = json.loads(line)
                except ValueError: continue
                sch, _, v = str(r.get("id") or "").partition(":")
                if not v or "PERSON" in sch or company_bid(sch, v) == r["bid"]: continue
                h = h16(f"{sch}:{v.strip().upper()}"); alias.setdefault(h[:3], []).append(f"{h[3:]} {r['bid']}")
        if (i // JOBS) % 8 == 7: print("shard", i, "files", n, "failed", len(fails), flush=True)
flush_names(); names = sorted(os.listdir(NAMEDIR))
with ThreadPoolExecutor(10) as ex:
    for fn in names: gate.acquire(); ex.submit(up, f"src/serve/names3/{fn[:-3]}.{JOB}.jl.gz", open(f"{NAMEDIR}/{fn}").read().rstrip("\n").split("\n"))
with ThreadPoolExecutor(10) as ex:
    for k, v in alias.items(): gate.acquire(); ex.submit(up, f"src/serve/ids/{k}.{JOB}.gz", v)
print("aliases", sum(map(len, alias.values())), "serve files", n, "name files", len(names), "failed", len(fails), flush=True)
if fails: raise SystemExit(f"{len(fails)} files failed to upload")
store.put(f"src/serve/meta4.{JOB}.json", json.dumps({"builds": builds, "files": n, "jobs": JOBS, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
