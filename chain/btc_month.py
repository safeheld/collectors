"""One month of Bitcoin payments that touch an address an exchange publishes as its own, or an address on a US sanctions list. From the public Amazon blockchain files.
Usage: btc_month.py YYYY-MM out.parquet"""
import calendar, datetime as dt, gzip, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb, pyarrow as pa
from concurrent.futures import ThreadPoolExecutor
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1], sys.argv[2]; y, m = map(int, ym.split("-")); s0 = time.time(); os.makedirs("/tmp/b", exist_ok=True)
seed = {w["a"]: 2 for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"] if w["c"] == "XBT"}
def sh(k):
    d = store.get(f"src/chain/published/{k:02x}.jl.gz"); return [r[0] for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l) if "BTC" in r[2]] if d else []
with ThreadPoolExecutor(12) as ex:
    for R in ex.map(sh, range(256)):
        for a in R: seed.setdefault(a, 1)
print("addresses looked for", len(seed), flush=True); assert len(seed) > 5000
c = duckdb.connect(); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'"); c.register("s_", pa.table({"a": list(seed), "k": list(seed.values())})); c.execute("create table s as select * from s_"); n = gb = 0; missing = []
for i in range(calendar.monthrange(y, m)[1]):
    d = dt.date(y, m, 1) + dt.timedelta(i)
    if d > dt.date.today() - dt.timedelta(2): break
    x = subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/btc/transactions/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x); raw = []
    if not ks: missing.append(str(d)); continue
    for j, k in enumerate(ks):
        r = f"/tmp/raw_{j}.parquet"; subprocess.run(["curl", "-sf", "--retry", "5", "-o", r, B + k], check=True); raw.append(r); gb += os.path.getsize(r) / 1e9
    c.execute(f"create or replace table t as select hash h, block_timestamp ts, list_transform(inputs, lambda x: x.address) ia, list_transform(inputs, lambda x: x.value) iv, list_transform(outputs, lambda x: x.address) oa, list_transform(outputs, lambda x: x.value) ov from read_parquet({raw}) where not is_coinbase")
    n += c.execute(f"copy (select * from t where h in (select h from (select h, unnest(ia) a from t union all select h, unnest(oa) from t) where a in (select a from s))) to '/tmp/b/{d}.parquet' (format parquet, compression zstd)").fetchone()[0]
    for r in raw: os.remove(r)
c.execute(f"copy (select distinct on (h) * from read_parquet('/tmp/b/*.parquet')) to '{out}' (format parquet, compression zstd)")
print(ym, "missing", missing, "read GB", round(gb), "payments kept", n, "file MB", round(os.path.getsize(out) / 1e6), "seconds", round(time.time() - s0), flush=True)
