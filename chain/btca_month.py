"""One month of Bitcoin: every address that was paid or paid, packed small, so a step in a money trail can show the address itself. Addresses only: no owner is named or looked for.
Usage: btca_month.py YYYY-MM OUTDIR"""
import calendar, datetime as dt, os, random, re, subprocess, sys, time
import duckdb, numpy as np, pyarrow as pa
from concurrent.futures import ThreadPoolExecutor
import baddr
S3 = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time(); os.makedirs("/tmp/b", exist_ok=True); LIM = int(os.environ.get("DAYS") or 99)
for q in range(8): os.makedirs(f"{out}/{q}", exist_ok=True)
c = duckdb.connect("/tmp/m.db"); c.execute("set memory_limit='10GB'; set temp_directory='/tmp/duck'; set preserve_insertion_order=false"); assert c.execute("select hash('bc1qm34lsc65zpw79lxes69zkqmk6ee3ewf0j77s3h')").fetchone()[0] is not None
def fetch(x): r, k = x; subprocess.run(["curl", "-sf", "--retry", "5", "-o", r, S3 + k], check=True); return r
for i in range(min(LIM, calendar.monthrange(y, m)[1])):
    d = dt.date(y, m, 1) + dt.timedelta(i)
    if d > dt.date.today() - dt.timedelta(2): break
    ks = re.findall(r"<Key>([^<]*parquet)", subprocess.run(["curl", "-s", "--retry", "5", f"{S3}?list-type=2&prefix=v1.0/btc/transactions/date={d}/"], capture_output=True, text=True).stdout)
    if not ks: print("missing", d, flush=True); continue
    with ThreadPoolExecutor(4) as ex: raw = list(ex.map(fetch, [(f"/tmp/raw_{j}.parquet", k) for j, k in enumerate(ks)]))
    c.execute(f"copy (select a, count(*)::uinteger n from (select unnest(list_transform(inputs, lambda x: x.address)) a from read_parquet({raw}) union all select unnest(list_transform(outputs, lambda x: x.address)) from read_parquet({raw})) where a is not null group by 1) to '/tmp/b/{d}.parquet' (format parquet, compression zstd)")
    for r in raw: os.remove(r)
L = baddr.lib(); F = {(k, p): open(f"{out}/{p >> 1}/{k}-{p:02d}-{ym}.bin", "wb") for k in "AB" for p in range(16)}; T = np.zeros(6, np.int64); tested = 0
c.execute("create table g as select a, sum(n)::uinteger n from read_parquet('/tmp/b/*.parquet') group by 1")
for b in c.execute("select a::varchar a, n, hash(a) h from g").fetch_record_batch(1_000_000):
    s = b.column(0).cast(pa.large_string()); t, p = baddr.decode(L, s); n = b.column(1).to_numpy(); h = b.column(2).to_numpy(); T += np.bincount(t, minlength=6)
    for i in random.sample(range(len(t)), min(300, len(t))):
        if t[i]: assert baddr.text(int(t[i]), p[i]) == s[i].as_py(), s[i].as_py(); tested += 1
    part = ((h << np.uint64(1)) >> np.uint64(60)).astype(np.int64)
    for k, sel, D, w in (("A", (t > 0) & (t < 4), baddr.A, 20), ("B", t > 3, baddr.B, 32)):
        r = np.empty(int(sel.sum()), D); r["h"], r["n"], r["t"], r["p"] = h[sel], n[sel], t[sel], p[sel][:, :w]; q = part[sel]; o = np.argsort(q, kind="stable"); r = r[o]; cut = np.searchsorted(q[o], np.arange(17))
        for z in range(16): r[cut[z]:cut[z + 1]].tofile(F[k, z])
for f in F.values(): f.close()
print(ym, "addresses", int(T.sum()), "kinds", T.tolist(), "read back and compared", tested, "GB", round(sum(os.path.getsize(f"{out}/{q}/{f}") for q in range(8) for f in os.listdir(f"{out}/{q}")) / 1e9, 2), "seconds", round(time.time() - s0), flush=True)
