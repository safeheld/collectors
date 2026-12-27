"""Reads the front page of Korean business sites and the company profile page of Japanese company sites, from the companies' own sites, robots.txt first, four pages a site at most, and keeps what asia_notice.py keeps: the company's name, official number, town and
the people who represent it. A site that names none leaves only its address in the list of sites read. Output src/names/asia/read/<jp or kr>/<part>/<n>.jl.gz. Goes on where it stopped. Prints counts only. Usage: asia_fetch.py <jp|kr> <part of 32> [...]"""
import collections, gzip, json, os, re, socket, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")]
import store, asia_notice as A; from imprint_read import get, allowed, LINK
socket.setdefaulttimeout(15); CC = sys.argv[1]; END = time.time() + float(os.environ.get("HOURS") or 5) * 3600; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); U = "src/names/asia/"
def lines(o): return [json.loads(l) for l in gzip.decompress(store.get(o)).decode().split("\n") if l]
def front(h, ok):
    if not ok(f"https://{h}/"): return None, "robots"
    try: return get(f"https://{h}/")
    except urllib.error.HTTPError as e: return None, f"answer {e.code}"
    except Exception: return get(f"http://{h}/")
def one(x):
    d, h = x
    try:
        ok = allowed(h); u, p = front(h, ok)
        if not u: return d, None, p
        if CC == "kr": r = A.korea(p); return d, u, r or "nothing"
        L = [(0 if A.JBEST.search(re.sub(r"<[^>]+>", "", t)) else 1, len(a), urllib.parse.urljoin(u, a)) for a, t in LINK.findall(p) if A.JLINK.search(re.sub(r"<[^>]+>", "", t)) or re.search(r"(?i)company|corporate|outline|gaiyo|profile|about", a)]
        for _, _, v in [l for l in sorted(set(L)) if l[2].startswith("http")][:2]:
            if not ok(v): continue
            try: v, q = get(v)
            except Exception: continue
            r = A.japan(q)
            if r and r["people"]: return d, v, r
        r = A.japan(p); return d, u, r or "nothing"
    except urllib.error.HTTPError as e: return d, None, f"answer {e.code}"
    except Exception as e: return d, None, type(e).__name__
import urllib.error
for part in sys.argv[2:]:
    part = f"{int(part):02d}"; B = {}
    for o, _ in sorted(store.ls(f"{U}urls/{CC}/{part}/")):
        for d, h in lines(o): B.setdefault(d, h)
    R = sorted(o for o, _ in store.ls(f"{U}read/{CC}/{part}/")); done = {x["d"] for o in R for x in lines(o)}; todo = [(d, B[d]) for d in sorted(B) if d not in done]; n = len(R); out = []; print(CC, "part", part, "websites", len(B), "read before", len(done), "left", len(todo), flush=True)
    def save():
        global n, out
        if out: store.put(f"{U}read/{CC}/{part}/{n:04d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in out).encode())); n += 1; out = []
    with ThreadPoolExecutor(int(os.environ.get("THREADS") or 48)) as ex:
        it = iter(todo); live = set(); last = time.time()
        while True:
            while len(live) < 120 and time.time() < END:
                x = next(it, None)
                if x is None: break
                live.add(ex.submit(one, x))
            if not live: break
            ok_, live = wait(live, timeout=60, return_when=FIRST_COMPLETED)
            for f in ok_:
                d, u, r = f.result(); st["sites"] += 1
                if isinstance(r, dict) and ("brn" in r or "names" in r): st["with a company"] += 1; st["with people named"] += bool(r.get("people")); out.append({"d": d, "u": u, "day": DAY, **{k: v for k, v in r.items() if v}})
                else: w = r if isinstance(r, str) else "private people in business" if "solo" in r else "several companies"; st["none: " + w] += 1; out.append({"d": d, "x": w})
            if len(out) >= 4000: save()
            if time.time() - last > 300: last = time.time(); print(time.strftime("%H:%M"), dict(st), flush=True)
    save()
    if time.time() >= END: break
print("DONE", dict(st), flush=True)
