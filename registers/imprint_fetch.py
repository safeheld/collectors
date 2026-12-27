"""Reads the legal notice of each website found by imprint_urls.py, from the company's own site: robots.txt first, then the one page. Keeps the company's name, register court and number, VAT number and the people who may act for it, the address and the day;
nothing else of the page. A site without a register number (sole traders, clubs, private people) leaves only its address in the list of sites read, so it is not asked again. One website is asked at most three times in all.
Output src/names/imprint/read/<part>/<n>.jl.gz. Goes on where it stopped. Prints counts only. Usage: imprint_fetch.py <part of 64> [...]"""
import collections, gzip, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")]
import store, socket; socket.setdefaulttimeout(15)
from imprint_read import notice
END = time.time() + float(os.environ.get("HOURS") or 5) * 3600; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); U = "src/names/imprint/"
def lines(o): return [json.loads(l) for l in gzip.decompress(store.get(o)).decode().split("\n") if l]
def one(x):
    u, r = notice(x[1], x[2])
    if not u and r in ("URLError", "timeout", "TimeoutError", "ConnectionResetError", "SSLError"): time.sleep(2); u, r = notice(x[1], x[2])
    return x, u, r
for part in sys.argv[1:]:
    part = f"{int(part):02d}"; B = {}
    for o, _ in sorted(store.ls(f"{U}urls/{part}/")):
        for d, h, u in lines(o): B.setdefault(d, (d, h, u))
    R = sorted(o for o, _ in store.ls(f"{U}read/{part}/")); done = {x["d"] for o in R for x in lines(o)}; todo = [B[d] for d in sorted(B) if d not in done]; n = len(R); out = []; print("part", part, "websites", len(B), "read before", len(done), "left", len(todo), flush=True)
    def save():
        global n, out
        if out: store.put(f"{U}read/{part}/{n:04d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in out).encode())); n += 1; out = []
    with ThreadPoolExecutor(int(os.environ.get("THREADS") or 48)) as ex:
        it = iter(todo); live = set(); last = time.time()
        while True:
            while len(live) < 120 and time.time() < END:
                x = next(it, None)
                if x is None: break
                live.add(ex.submit(one, x))
            if not live: break
            ok, live = wait(live, timeout=60, return_when=FIRST_COMPLETED)
            for f in ok:
                try: x, u, r = f.result()
                except Exception as e: st["error " + type(e).__name__] += 1; continue
                st["sites"] += 1
                if u: st["with a register number"] += 1; st["with people named"] += bool(r["people"]); out.append({"d": x[0], "u": u, "day": DAY, **{k: v for k, v in r.items() if v}})
                else: st["none: " + str(r)] += 1; out.append({"d": x[0], "x": str(r)})
            if len(out) >= 4000: save()
            if time.time() - last > 300: last = time.time(); print(time.strftime("%H:%M"), dict(st), flush=True)
    save()
    if time.time() >= END: break
print("DONE", dict(st), flush=True)
