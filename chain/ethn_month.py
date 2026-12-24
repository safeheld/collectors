"""One month of ether payments on Ethereum, from the public Amazon blockchain files, added up by payer and payee. Same output as chain/eth_month.py, amounts in ether.
Read from the record of every step inside every transaction, so money a contract pays out (an exchange's batch withdrawal, a mixer's payout) counts as well as direct payments. 0.005 ether or more.
Money that goes out and comes back between the same two accounts inside one transaction (a flash loan, a coin wrapped and unwrapped) is netted off, because nobody was paid.
Only the columns needed are read, over the network. Usage: ethn_month.py YYYY-MM out.parquet"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time(); D = f"/tmp/n-{ym}"; os.makedirs(D, exist_ok=True); LIM = int(os.environ.get("DAYS") or 99)
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(2)); days = [dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)][:LIM]
c = duckdb.connect(); c.execute("install httpfs; load httpfs; set memory_limit='11GB'; set temp_directory='/tmp/duck'; set http_retries=8; set http_timeout=120000"); missing = []; n = 0
for d in days:
    ks = re.findall(r"<Key>([^<]*parquet)", subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/eth/traces/date={d}/"], capture_output=True, text=True).stdout)
    if not ks: missing.append(str(d)); continue
    for t in range(5):
        try:
            n += c.execute(f"""copy (select unhex(right(case when v>0 then a else b end,40)) f, unhex(right(case when v>0 then b else a end,40)) t, 0::tinyint k, sum(abs(v))/1e18 v, count(*) n, min(ts) t0, max(ts) t1 from
                (select transaction_hash, least(from_address,to_address) a, greatest(from_address,to_address) b, sum(case when from_address<to_address then value else -value end) v, min(block_timestamp) ts from read_parquet({[B + k for k in ks]}) where value>=1e15 and status=1 and (trace_type='call' and call_type='call' or trace_type in ('create','suicide')) and length(from_address)=42 and length(to_address)=42 and from_address<>to_address group by 1,2,3) where abs(v)>=5e15 group by 1,2) to '{D}/{d}.parquet' (format parquet, compression zstd)""").fetchone()[0]; break
        except Exception as e: print(d, "again", str(e)[:120], flush=True); time.sleep(15 * (t + 1))
    else: sys.exit(f"could not read {d}")
if len(missing) > 2: sys.exit(f"{len(missing)} days have no file: {missing[:4]}")
c.execute(f"copy (select f,t,k,sum(v) v,sum(n)::bigint n,min(t0) t0,max(t1) t1 from read_parquet('{D}/*.parquet') group by 1,2,3) to '{out}' (format parquet, compression zstd)")
r = c.execute(f"select count(*), sum(n), sum(v) from read_parquet('{out}')").fetchone()
print("ether", ym, "days", len(days) - len(missing), "missing", missing, "pairs", r[0], "payments", int(r[1]), "ether m", round(r[2] / 1e6, 1), "file MB", round(os.path.getsize(out) / 1e6), "seconds", round(time.time() - s0), flush=True)
