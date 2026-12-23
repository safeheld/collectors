"""One month of USDT payments on TON (The Open Network), from the public Amazon blockchain files, added up by payer and payee. Same output as chain/eth_month.py, amounts in dollars;
an account is its 32-byte number. Failed transfers are left out. Usage: ton_month.py YYYY-MM out.parquet"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time(); D = f"/tmp/d-{ym}"; os.makedirs(D, exist_ok=True); LIM = int(os.environ.get("DAYS") or 99)
USDT = "0:B113A994B5024A16719F69139328EB759596C38A25F59028B146FECDC3621DFE"   # the USDT contract Tether publishes for TON
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(1)); days = [dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)][:LIM]
c = duckdb.connect(); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'"); gb = 0; missing = []
for d in days:
    ks = re.findall(r"<Key>([^<]*)</Key>", subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.1/ton/jetton_events/date={d}/"], capture_output=True, text=True).stdout)
    if not ks: missing.append(str(d)); continue
    raw = []
    for i, k in enumerate(ks): subprocess.run(["curl", "-sf", "--retry", "8", "--retry-all-errors", "-o", f"/tmp/raw_{i}.parquet", B + k], check=True); raw.append(f"/tmp/raw_{i}.parquet")
    gb += sum(os.path.getsize(r) for r in raw)
    c.execute(f"""copy (select unhex(substr(source,3)) f, unhex(substr(destination,3)) t, 1::tinyint k, sum(v) v, count(*) n, min(ts) t0, max(ts) t1 from
        (select source, destination, amount::double/1e6 v, to_timestamp(utime) ts from read_parquet({raw}) where type='transfer' and not tx_aborted and upper(jetton_master)='{USDT}' and amount>=1000000 and source<>destination
           and regexp_full_match(source,'0:[0-9A-Fa-f]{{64}}') and regexp_full_match(destination,'0:[0-9A-Fa-f]{{64}}') qualify row_number() over (partition by tx_hash, tx_lt, source, destination, amount)=1) group by 1,2) to '{D}/{d}.parquet' (format parquet, compression zstd)""")
    for r in raw: os.remove(r)
if len(missing) == len(days): sys.exit(f"no files for ton {ym}")
c.execute(f"copy (select f,t,k,sum(v) v,sum(n)::bigint n,min(t0) t0,max(t1) t1 from read_parquet('{D}/*.parquet') group by 1,2,3) to '{out}' (format parquet, compression zstd)")
r = c.execute(f"select count(*), coalesce(sum(n),0), coalesce(sum(v),0), min(octet_length(f)), max(octet_length(t)) from read_parquet('{out}')").fetchone()
print("ton", ym, "days", len(days) - len(missing), "missing", missing[:4], len(missing), "read GB", round(gb / 1e9, 1), "pairs", r[0], "payments", int(r[1]), "dollars bn", round(r[2] / 1e9, 2), "bytes", r[3], r[4], "file MB", round(os.path.getsize(out) / 1e6, 1), "seconds", round(time.time() - s0), flush=True)
