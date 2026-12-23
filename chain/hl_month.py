"""One month of US-dollar (USDC) payments between accounts on Hyperliquid, from the public Amazon blockchain files, added up by payer and payee. Same output as chain/eth_month.py.
Counted: sends, spot transfers and internal transfers of USDC of 1 dollar or more between two different accounts. Moves between one account's own balances and sub-accounts are left out.
Usage: hl_month.py YYYY-MM out.parquet"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time(); D = f"/tmp/d-{ym}"; os.makedirs(D, exist_ok=True); LIM = int(os.environ.get("DAYS") or 99)
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(1)); days = [dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)][:LIM]
c = duckdb.connect(); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'"); gb = 0; missing = []
for d in days:
    ks = re.findall(r"<Key>([^<]*)</Key>", subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.1/hyperliquid/parquet/ledger_updates/date={d}/"], capture_output=True, text=True).stdout)
    if not ks: missing.append(str(d)); continue
    raw = []
    for i, k in enumerate(ks): subprocess.run(["curl", "-sf", "--retry", "8", "--retry-all-errors", "-o", f"/tmp/raw_{i}.parquet", B + k], check=True); raw.append(f"/tmp/raw_{i}.parquet")
    gb += sum(os.path.getsize(r) for r in raw)
    c.execute(f"""copy (select unhex(substr(f,3)) f, unhex(substr(t,3)) t, 2::tinyint k, sum(v) v, count(*) n, min(ts) t0, max(ts) t1 from
        (select lower("user") f, lower(destination) t, coalesce(usdc, amount)::double v, "time" ts from read_parquet({raw}, union_by_name=true)
          where (type in ('send','spotTransfer') and token='USDC' or type='internalTransfer' and token is null) and coalesce(usdc, amount)>=1 and lower("user")<>lower(destination)
            and regexp_full_match(lower("user"),'0x[0-9a-f]{{40}}') and regexp_full_match(lower(destination),'0x[0-9a-f]{{40}}') qualify row_number() over (partition by hash, "user", destination, type, coalesce(usdc, amount), "time")=1) group by 1,2) to '{D}/{d}.parquet' (format parquet, compression zstd)""")
    for r in raw: os.remove(r)
if len(missing) == len(days): sys.exit(f"no files for hl {ym}")
c.execute(f"copy (select f,t,k,sum(v) v,sum(n)::bigint n,min(t0) t0,max(t1) t1 from read_parquet('{D}/*.parquet') group by 1,2,3) to '{out}' (format parquet, compression zstd)")
r = c.execute(f"select count(*), coalesce(sum(n),0), coalesce(sum(v),0) from read_parquet('{out}')").fetchone()
print("hl", ym, "days", len(days) - len(missing), "missing", missing[:4], len(missing), "read GB", round(gb / 1e9, 2), "pairs", r[0], "payments", int(r[1]), "dollars bn", round(r[2] / 1e9, 2), "file MB", round(os.path.getsize(out) / 1e6, 1), "seconds", round(time.time() - s0), flush=True)
