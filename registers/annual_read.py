"""Reads the companies each group says it owns from the yearly report on the group's own website (addresses: registers/annual_urls.py; reading: annual_list.py; politeness: annual_fetch.py). At most three files a website, one at a time, newest first; it stops at the first that holds a list
of ten companies or more. Only the list, the names the report is about, its year and its address are kept. Output src/annual/own/<part of 32>.jl.gz; goes on where it stopped; a website is read again when 300 days old. Prints counts only. Usage: annual_read.py <part> [...] | annual_read.py test <address> ..."""
import collections, concurrent.futures as cf, gzip, hashlib, json, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")]
import annual_fetch as F, socket; socket.setdefaulttimeout(60); st = collections.Counter(); T0 = time.time(); DAY = time.strftime("%Y-%m-%d")
def site(d, U):
    best = {"site": d, "read": DAY}; whys = []
    for n, u in enumerate(U[:3]):
        if n: time.sleep(2)
        try: why, N, L = F.report(u)
        except Exception as e: why, N, L = type(e).__name__, [], []
        whys.append(why or f"{len(L)} lines")
        if len(L) > len(best.get("rows") or []): best |= {"rows": L, "names": N, "url": u, "end": F.year(u)}
        if len(L) >= 10 or why in ("closed by robots.txt", "answer 403", "answer 429", "answer 401"): break
    best["why"] = whys; return best
if __name__ == "__main__":
    if sys.argv[1] == "test":
        for u in sys.argv[2:]: r = site(u.split("/")[2], [u]); print(r["why"], r.get("names"), (r.get("rows") or [])[:3])
        raise SystemExit
    import store; A = collections.defaultdict(list)
    for k, _ in store.ls("src/annual/urls/"):
        for l in gzip.decompress(store.get(k)).decode().split("\n"):
            if l: d, u = json.loads(l); A[d] += u
    print("websites with a report", len(A), flush=True); old = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 300 * 86400))
    rank = lambda u: (0 if re.search(r"(?i)anteilsbesitz|shareholdings|subsidiar|beteiligungsliste|undertakings", u) else 1, -(F.year(u) or 0), len(u))
    for part in sys.argv[1:]:
        K = f"src/annual/own/{int(part):02d}.jl.gz"; out = {}
        for l in gzip.decompress(store.get(K) or gzip.compress(b"")).decode().split("\n"):
            if l: r = json.loads(l); out[r["site"]] = r
        todo = [d for d in sorted(A, key=lambda d: hashlib.sha1(d.encode()).digest()) if int(hashlib.sha1(d.encode()).hexdigest()[:8], 16) % 32 == int(part) and (out.get(d) or {}).get("read", "") < old]; print("part", part, "held", len(out), "to read", len(todo), flush=True); n = 0
        keep = lambda: store.put(K, gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in out.values()).encode()))
        ex = cf.ThreadPoolExecutor(24); W = {ex.submit(site, d, sorted(dict.fromkeys(A[d]), key=rank)): d for d in todo}; left = set(W)
        while left:
            done, left = cf.wait(left, timeout=900, return_when=cf.FIRST_COMPLETED)
            if not done:   # a website that sends its report a few letters at a time held a whole job for four hours: after 15 minutes without any answer the rest are noted and left
                for f in left: out[W[f]] = {"site": W[f], "read": DAY, "why": ["no end within the time allowed"]}; st["no end within the time allowed"] += 1
                break
            for f in done:
                try: r = f.result()
                except cf.CancelledError: continue
                except Exception as e: st[type(e).__name__] += 1; continue
                out[r["site"]] = r; n += 1; st["websites"] += 1; st["with a list"] += bool(r.get("rows")); st["companies listed"] += len(r.get("rows") or []); st[str(r["why"][-1]) if "lines" not in str(r["why"][-1]) else "report read"] += 1
                if n % 300 == 0: keep(); print(n, dict(st), int(time.time() - T0), "s", flush=True)
            if time.time() - T0 > 18600: [g.cancel() for g in left]
        ex.shutdown(wait=False, cancel_futures=True)
        keep(); print("stored", len(out), dict(st), flush=True)
        if time.time() - T0 > 18600: break
    sys.stdout.flush(); os._exit(0)   # does not wait for a website that never ends
