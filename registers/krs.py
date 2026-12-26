"""Poland's National Court Register (KRS), register of businesses, from the Ministry of Justice open API: one current extract per number.
Personal data is removed before anything is stored. Work is split into slices of 2,000 numbers; finished slices are skipped, so the
job can be run again until the register is complete, and later to refresh it.
Usage: krs.py <job> <jobs> [hours, default 5]. Output: src/reg-pl/<slice>.jl.gz. Prints counts only.
       krs.py daily: the register says every day which companies changed; those are read again. Output: src/reg-pl-new/<day>.jl.gz, laid over the slices by graph/build_pl.py."""
import concurrent.futures as cf, gzip, json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
DAILY = sys.argv[1] == "daily"; J, N, H = (0, 1, 5) if DAILY else (int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 5); TOP, STEP, T0 = 1_287_999, 2000, time.time()   # newer numbers come with the daily list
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
def changed(day):   # the register numbers with an entry on that day
    for t in range(5):
        try: return sorted({int(x) for x in json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api-krs.ms.gov.pl/api/Krs/Biuletyn/{day}", headers=UA), timeout=90).read() or b"[]")})
        except urllib.error.HTTPError as e:
            if e.code in (204, 404): return []
            time.sleep(10 * (t + 1))
        except Exception: time.sleep(10 * (t + 1))
    return None
if DAILY:
    held = {k.split("/")[-1][:10] for k, _ in store.ls("src/reg-pl-new/")}; first = max(held, default="2026-12-20")   # the slices were read from the 20th on
    day = time.gmtime(time.time() - 86400); days = []; d = time.mktime(time.strptime(first, "%Y-%m-%d")) + 86400 + 43200
    while time.strftime("%Y-%m-%d", time.localtime(d)) <= time.strftime("%Y-%m-%d", day): days.append(time.strftime("%Y-%m-%d", time.localtime(d))); d += 86400
    if len(days) > 30: raise SystemExit("more than a month behind: read the slices again")
    N_ = {}; got = []
    for x in days:
        c = changed(x)
        if c is None: print("no list for", x, "stopping there", flush=True); break
        N_[x] = c; got.append(x); print(x, "companies with an entry", len(c), flush=True)
    todo = sorted({n for x in got for n in N_[x]})
    with cf.ThreadPoolExecutor(4) as ex: R = dict(zip(todo, ex.map(one, todo)))
    f = [n for n, r in R.items() if r == "failed"]; print("read again", len(todo), "not answered", len(f), "minutes", int((time.time() - T0) / 60), flush=True)
    if len(f) > max(20, len(todo) // 50): raise SystemExit("too many not answered: nothing written, the same days are read next time")
    if got: store.put(f"src/reg-pl-new/{got[-1]}.jl.gz", gzip.compress(("\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in [x if isinstance(x, dict) else {"krs": "%010d" % n, "gone": True} for n, x in R.items() if x != "failed"]) + "\n").encode()))   # gone: no current extract any more, or an association, which this register of businesses does not hold
    raise SystemExit(0)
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
