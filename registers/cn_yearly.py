"""Yearly reports of China's listed companies (their own official filings on the disclosure site the regulator names, cninfo.com.cn): the pages with directors, holders, controller and companies owned were cut out beforehand and lie in our storage in bundles of 40.
This reads the tables on those pages and keeps the facts. Prints counts only.   Usage: cn_yearly.py <share> <of>"""
import collections, gzip, io, json, os, signal, sys, tarfile, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "cn")]; from chunks import store
import arparse
k, n = int(sys.argv[1]), int(sys.argv[2]); P = "src/names/cnlisted/"; st = collections.Counter(); have = {x.split("/")[-1].split(".")[0] for x, _ in store.ls(P + "ar25facts/")}
def late(*a): raise TimeoutError()
signal.signal(signal.SIGALRM, late)
for o in sorted(x for x, _ in store.ls(P + "ar25/")):
    b = o.split("/")[-1].split(".")[0]
    if int(b[1:]) % n != k or b in have: continue
    T = tarfile.open(fileobj=io.BytesIO(store.get(o))); R = []
    for m in T.getmembers():
        if not m.name.endswith(".json"): continue
        g = json.load(T.extractfile(m)); open("/tmp/c.pdf", "wb").write(T.extractfile(m.name[:-5] + ".pdf").read()); signal.alarm(150)
        try: f = arparse.read("/tmp/c.pdf", g); signal.alarm(0)
        except Exception as e: signal.alarm(0); st["not read: " + type(e).__name__] += 1; continue
        f.update({x: g[x] for x in ("c", "s", "u", "d")}); R.append(f); st["reports"] += 1
        for w in ("people", "holders", "controllers", "subs"): st["with " + w] += bool(f[w]); st[w] += len(f[w])
    store.put(P + f"ar25facts/{b}.jl.gz", gzip.compress(("\n".join(json.dumps(x, ensure_ascii=False) for x in R) + "\n").encode())); st["bundles"] += 1; print(b, dict(st), flush=True)
print("DONE", dict(st))
