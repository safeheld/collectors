"""One month of the whole Bitcoin record, made small enough to work on. Every address is kept as a 64-bit number (hash), so nothing here can be read back into an address. Two outputs:
  btcs-YYYY-MM.parquet  a, b       addresses that signed one payment together (the first with each of the others): the same keys control both
  btcp-YYYY-MM.parquet  f, t, v, n who paid whom, the first signing address standing for the payer; money sent back to a signing address is left out
Payments that mix many parties (four or more equal amounts out) are left out of the first. From the public Amazon blockchain files.
Usage: btcf_month.py YYYY-MM OUTDIR"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
from concurrent.futures import ThreadPoolExecutor
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time(); os.makedirs(out, exist_ok=True); os.makedirs("/tmp/b", exist_ok=True)
c = duckdb.connect("/tmp/m.db"); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'; set preserve_insertion_order=false"); n = mixed = 0; gb = 0.0; missing = []
def fetch(x): r, k = x; subprocess.run(["curl", "-sf", "--retry", "5", "-o", r, B + k], check=True); return r
for i in range(calendar.monthrange(y, m)[1]):
    d = dt.date(y, m, 1) + dt.timedelta(i)
    if d > dt.date.today() - dt.timedelta(2): break
    x = subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/btc/transactions/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x)
    if not ks: missing.append(str(d)); continue
    with ThreadPoolExecutor(4) as ex: raw = list(ex.map(fetch, [(f"/tmp/raw_{j}.parquet", k) for j, k in enumerate(ks)]))
    gb += sum(os.path.getsize(r) for r in raw) / 1e9
    # each payment once; hash() of the text is DuckDB's own 64-bit hash and does not change between runs of one version
    c.execute(f"""create or replace table t as select list_distinct(list_transform(list_filter(inputs, lambda x: x.address is not null), lambda x: hash(x.address))) ia, list_transform(list_filter(outputs, lambda x: x.address is not null), lambda x: {{'a': hash(x.address), 'v': x.value}}) o, list_transform(outputs, lambda x: x.value) ov
      from read_parquet({raw}) where not is_coinbase qualify row_number() over (partition by hash)=1""")
    c.execute("create or replace table u as select row_number() over () id, ia, o, (len(ov)>=4 and list_max(list_transform(map_values(list_histogram(ov)), lambda z: z))>=4) mix from t where len(ia)>0")
    a, b = c.execute("select count(*), sum(mix::int) from u").fetchone(); n += a; mixed += b or 0
    c.execute(f"copy (select distinct ia[1] a, unnest(ia[2:]) b from u where not mix and len(ia)>1) to '/tmp/b/s{d}.parquet' (format parquet, compression zstd)")
    c.execute(f"copy (select f, x.a t, sum(x.v) v, count(*) n from (select ia[1] f, ia, unnest(o) x from u where not mix) where not list_contains(ia, x.a) group by 1,2) to '/tmp/b/p{d}.parquet' (format parquet, compression zstd)")
    for r in raw: os.remove(r)
c.execute(f"copy (select distinct a, b from read_parquet('/tmp/b/s*.parquet') order by a) to '{out}/btcs-{ym}.parquet' (format parquet, compression zstd)")
c.execute(f"copy (select f, t, sum(v)::float v, sum(n)::int n from read_parquet('/tmp/b/p*.parquet') group by 1,2 order by f) to '{out}/btcp-{ym}.parquet' (format parquet, compression zstd)")
q = lambda k: c.execute(f"select count(*) from read_parquet('{out}/{k}-{ym}.parquet')").fetchone()[0]
print(ym, "duckdb", duckdb.__version__, "check", c.execute("select hash('bc1qm34lsc65zpw79lxes69zkqmk6ee3ewf0j77s3h')").fetchone()[0], "missing", missing, "read GB", round(gb, 1), "payments", n, "mixed", mixed, "signed together", q("btcs"), "paid", q("btcp"), "MB", [round(os.path.getsize(f"{out}/{f}") / 1e6) for f in sorted(os.listdir(out))], "seconds", round(time.time() - s0), flush=True)
