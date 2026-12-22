"""Poland's National Court Register (KRS), register of businesses, from the Ministry of Justice open API: one current extract per number.
Personal data is removed before anything is stored. Work is split into slices of 2,000 numbers; finished slices are skipped, so the
job can be run again until the register is complete, and later to refresh it.
Usage: krs.py <job> <jobs> [hours, default 5]. Output: src/reg-pl/<slice>.jl.gz. Prints counts only."""
import concurrent.futures as cf, gzip, json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
J, N, H = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 5; TOP, STEP, T0 = 1_230_000, 2000, time.time()
UA = {"User-Agent": "Buckingham Intelligence info@buckinghamcapitalconsulting.co.uk", "Accept": "application/json"}; DROP = {"nazwisko", "imiona", "identyfikator", "pesel", "dataUrodzenia"}
def clean(x):
    if isinstance(x, dict): return {k: clean(v) for k, v in x.items() if k not in DROP and v not in (None, "", {}, [])}
    return [clean(v) for v in x] if isinstance(x, list) else x
def get(n):
    u = "https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/%010d?rejestr=P&format=json" % n
    for t in range(5):
        try: b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read(); return json.loads(b) if b.strip() else None
        except urllib.error.HTTPError as e:
            if e.code in (204, 404): return None
            time.sleep(6 * (t + 1))
        except ValueError: return None
        except Exception: time.sleep(4 * (t + 1))
    return "failed"
def one(n):
    r = get(n)
    if not isinstance(r, dict): return r
    o = r.get("odpis") or {}; a, d = o.get("naglowekA") or {}, o.get("dane") or {}; two = clean(d.get("dzial2") or {})
    return {"krs": "%010d" % n, "registered": a.get("dataRejestracjiWKRS"), "last_entry": a.get("dataOstatniegoWpisu"), "d1": clean(d.get("dzial1") or {}), "organs": two, "d4": sorted(k for k, v in (d.get("dzial4") or {}).items() if v), "d6": clean(d.get("dzial6") or {})}
have = {k for k, _ in store.ls("src/reg-pl/")}; done = ok = bad = 0
with cf.ThreadPoolExecutor(4) as ex:
    for s in range(J, TOP // STEP + 1, N):
        o = f"src/reg-pl/{s:04d}.jl.gz"
        if o in have: continue
        if time.time() - T0 > H * 3600: break
        R = list(ex.map(one, range(max(1, s * STEP), (s + 1) * STEP))); f = sum(r == "failed" for r in R); rows = [r for r in R if isinstance(r, dict)]
        if f > 20: bad += 1; print("slice", s, "not answered", f, flush=True); time.sleep(60); continue   # left for the next run
        store.put(o, gzip.compress(("\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n").encode())); done += 1; ok += len(rows)
        if done % 10 == 0: print("slices", done, "companies", ok, "minutes", int((time.time() - T0) / 60), flush=True)
print("job", J, "slices", done, "companies", ok, "slices left for next run", bad, flush=True)
