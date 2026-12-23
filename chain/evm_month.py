"""One month of US-dollar coin payments (USDT and USDC) on Arbitrum or Base, from the public Amazon blockchain files, added up by payer, payee and coin. Same output as chain/eth_month.py.
Usage: evm_month.py CHAIN YYYY-MM out.parquet"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
from concurrent.futures import ThreadPoolExecutor
COIN = {"arb": {"0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9": 1, "0xaf88d065e77c8cc2239327c5edb3a432268e5831": 2, "0xff970a61a04b1ca14834a43f5de4533ebddb5cc8": 2},   # USDT; USDC issued there; USDC brought over from Ethereum
        "base": {"0xfde4c96c8593536e31f229ea8f37b2ada2699bb2": 1, "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": 2, "0xd9aaec86b65d86f6a7b5b1b0c42ffa531710b6ca": 2}}
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ch, ym, out = sys.argv[1:4]; T = COIN[ch]; y, m = map(int, ym.split("-")); s0 = time.time(); os.makedirs("/tmp/d", exist_ok=True)
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(1)); days = [dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)]
c = duckdb.connect(); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'"); gb = pay = 0; missing = []; case = " ".join(f"when '{a}' then {k}" for a, k in T.items())
def fetch(x): r, k = x; subprocess.run(["curl", "-sf", "--retry", "5", "-o", r, B + k], check=True); return r
for d in days:
    x = subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.1/sonarx/{dict(arb='arbitrum', base='base')[ch]}/transfers/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x)
    if not ks: missing.append(str(d)); continue
    with ThreadPoolExecutor(6) as ex: raw = list(ex.map(fetch, [(f"/tmp/raw_{i}.parquet", k) for i, k in enumerate(ks)]))
    gb += sum(os.path.getsize(r) for r in raw)
    # a payment can be delivered twice across files, so each one is counted once by transaction and position
    pay += c.execute(f"""copy (select unhex(right(from_address,40)) f, unhex(right(to_address,40)) t, k, sum(v) v, count(*) n, min(ts) t0, max(ts) t1 from
        (select from_address, to_address, case lower(token_address) {case} end k, source_value/1e6 v, datetime ts from read_parquet({raw}) where lower(token_address) in ({','.join(f"'{a}'" for a in T)}) and source_value>=1000000 and length(from_address)=42 and length(to_address)=42
         qualify row_number() over (partition by transaction_hash, log_index)=1) group by 1,2,3) to '/tmp/d/{d}.parquet' (format parquet, compression zstd)""").fetchone()[0]
    for r in raw: os.remove(r)
if len(missing) == len(days): sys.exit(f"no files for {ch} {ym}")
c.execute(f"copy (select f,t,k,sum(v) v,sum(n)::bigint n,min(t0) t0,max(t1) t1 from read_parquet('/tmp/d/*.parquet') group by 1,2,3) to '{out}' (format parquet, compression zstd)")
r = c.execute(f"select count(*), sum(n), sum(v) from read_parquet('{out}')").fetchone()
print(ch, ym, "days", len(days) - len(missing), "missing", missing, "read GB", round(gb / 1e9, 1), "pairs", r[0], "payments", int(r[1]), "dollars bn", round(r[2] / 1e9, 1), "file MB", round(os.path.getsize(out) / 1e6), "seconds", round(time.time() - s0), flush=True)
