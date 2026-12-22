import urllib.request, json, time, functools, concurrent.futures as cf
print = functools.partial(print, flush=True)
UA = {"User-Agent": "Buckingham Intelligence info@buckinghamcapitalconsulting.co.uk", "Accept": "application/json"}
def get(n):
    u = "https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/%010d?rejestr=P&format=json" % n
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read())
    except urllib.error.HTTPError as e: return e.code
    except Exception as e: return repr(e)[:60]
t = time.time()
with cf.ThreadPoolExecutor(6) as ex: R = list(ex.map(get, list(range(500000, 500060)) + list(range(1190000, 1190010)) + list(range(1220000, 1220010))))
print("seconds", time.time() - t, "ok", sum(isinstance(r, dict) for r in R), [r for r in R if not isinstance(r, dict)][:30])
def shape(x, d=0):
    if isinstance(x, dict): return {k: shape(v, d + 1) for k, v in x.items()} if d < 7 else "..."
    if isinstance(x, list): return [shape(x[0], d + 1)] if x else []
    return type(x).__name__
ok = [r for r in R if isinstance(r, dict)]
big = max(ok, key=lambda r: len(json.dumps(r))); print("KRS", json.dumps(shape(big), ensure_ascii=False)[:5000])
for r in ok[:3]: d = r["odpis"]["dane"]["dzial1"]; print("KRS ex", json.dumps(d.get("danePodmiotu"), ensure_ascii=False)[:500], json.dumps(d.get("siedzibaIAdres"), ensure_ascii=False)[:300], json.dumps(d.get("kapital"), ensure_ascii=False)[:200], list(d))
print("KRS dz6", [list((r["odpis"]["dane"].get("dzial6") or {})) for r in ok if r["odpis"]["dane"].get("dzial6")][:10])
