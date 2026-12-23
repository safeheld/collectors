"""One month of Bitcoin read again, only for the addresses the full record named (chain/btcf_name.py): the address itself, what it spent, how often, first and last day.
Usage: btcf_text.py YYYY-MM names.parquet out.parquet"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
from concurrent.futures import ThreadPoolExecutor
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, names, out = sys.argv[1:4]; y, m = map(int, ym.split("-")); s0 = time.time(); os.makedirs("/tmp/b", exist_ok=True)
c = duckdb.connect("/tmp/x.db"); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'; set preserve_insertion_order=false"); c.execute(f"create table k as select h, ex, g from '{names}'"); print("names", c.execute("select count(*) from k").fetchone()[0], flush=True)
def fetch(x): r, k = x; subprocess.run(["curl", "-sf", "--retry", "5", "-o", r, B + k], check=True); return r
for i in range(calendar.monthrange(y, m)[1]):
    d = dt.date(y, m, 1) + dt.timedelta(i)
    if d > dt.date.today() - dt.timedelta(2): break
    ks = re.findall(r"<Key>([^<]*parquet)", subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/btc/transactions/date={d}/"], capture_output=True, text=True).stdout)
    if not ks: continue
    with ThreadPoolExecutor(4) as ex: raw = list(ex.map(fetch, [(f"/tmp/raw_{j}.parquet", k) for j, k in enumerate(ks)]))
    c.execute(f"""copy (with t as (select hash, inputs from read_parquet({raw}) where not is_coinbase qualify row_number() over (partition by hash)=1), i as (select t.hash th, x.address a, x.value v from (select hash, unnest(inputs) x from t) t where x.address is not null)
      select i.a, any_value(k.ex) ex, any_value(k.g) g, sum(i.v) v, count(distinct th) n, date '{d}' t0, date '{d}' t1 from i join k on hash(i.a)=k.h group by i.a) to '/tmp/b/{d}.parquet' (format parquet, compression zstd)""")
    for r in raw: os.remove(r)
c.execute(f"copy (select a, any_value(ex) ex, any_value(g) g, sum(v) v, sum(n)::bigint n, min(t0) t0, max(t1) t1 from read_parquet('/tmp/b/*.parquet') group by a) to '{out}' (format parquet, compression zstd)")
print(ym, "addresses", c.execute(f"select count(*), sum(v) from '{out}'").fetchone(), "MB", round(os.path.getsize(out) / 1e6), "seconds", round(time.time() - s0), flush=True)
