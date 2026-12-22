"""One month of US-dollar coin payments (USDT and USDC) on Ethereum, from the public Amazon blockchain files, added up by payer, payee and coin.
Usage: eth_month.py YYYY-MM out.parquet"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1], sys.argv[2]; y, m = map(int, ym.split("-")); s0 = time.time(); os.makedirs("/tmp/d", exist_ok=True)
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(2)); days = [dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)]
c = duckdb.connect(); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'"); gb = pay = 0; missing = []
for d in days:
    x = subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/eth/token_transfers/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x); raw = []
    if not ks: missing.append(str(d)); continue
    for i, k in enumerate(ks):
        r = f"/tmp/raw_{i}.parquet"; subprocess.run(["curl", "-sf", "--retry", "5", "-o", r, B + k], check=True); raw.append(r); gb += os.path.getsize(r)
    pay += c.execute(f"""copy (select unhex(right(from_address,40)) f, unhex(right(to_address,40)) t, case when lower(token_address)='0xdac17f958d2ee523a2206206994597c13d831ec7' then 1 else 2 end k,
        sum(value)/1e6 v, count(*) n, min(block_timestamp) t0, max(block_timestamp) t1 from read_parquet({raw})
        where lower(token_address) in ('0xdac17f958d2ee523a2206206994597c13d831ec7','0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48') and value>=1000000 group by 1,2,3) to '/tmp/d/{d}.parquet' (format parquet, compression zstd)""").fetchone()[0]
    for r in raw: os.remove(r)
c.execute(f"copy (select f,t,k,sum(v) v,sum(n) n,min(t0) t0,max(t1) t1 from read_parquet('/tmp/d/*.parquet') group by 1,2,3) to '{out}' (format parquet, compression zstd)")
r = c.execute(f"select count(*), sum(n), sum(v) from read_parquet('{out}')").fetchone()
print(ym, "days", len(days) - len(missing), "missing", missing, "read GB", round(gb / 1e9, 1), "pairs", r[0], "payments", int(r[1]), "dollars bn", round(r[2] / 1e9), "file MB", round(os.path.getsize(out) / 1e6), "seconds", round(time.time() - s0), flush=True)
