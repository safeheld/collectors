"""One month of payments in a blockchain's own coin: ether on Arbitrum and Base, BNB on BNB Chain, from the public Amazon blockchain files, added up by payer and payee. Same output as chain/ethn_month.py.
Arbitrum and Base are read from every step inside every transaction, so money a contract pays out counts. For BNB Chain only the payments people signed are published, not what contracts pay out.
0.005 ether or 0.02 BNB or more. Money that goes out and comes back between the same two accounts inside one transaction is netted off. Usage: native_month.py arbn|basen|bnbn YYYY-MM out.parquet"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; net, ym, out = sys.argv[1:4]; y, m = map(int, ym.split("-")); s0 = time.time(); D = f"/tmp/n-{net}-{ym}"; os.makedirs(D, exist_ok=True); LIM = int(os.environ.get("DAYS") or 99)
P = {"arbn": "v1.1/sonarx/arbitrum/traces", "basen": "v1.1/sonarx/base/traces", "bnbn": "v1.1/bnb/transactions"}[net]; MIN = 0.02 if net == "bnbn" else 0.005
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(2)); days = [dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)][:LIM]
c = duckdb.connect(); c.execute("install httpfs; load httpfs; set memory_limit='11GB'; set temp_directory='/tmp/duck'; set http_retries=8; set http_timeout=120000"); missing = []; done = 0
def files(d):
    ks, tok = [], ""
    while True:
        s = subprocess.run(["curl", "-s", "--retry", "5", "-G", B, "--data-urlencode", "list-type=2", "--data-urlencode", f"prefix={P}/date={d}/"] + (["--data-urlencode", f"continuation-token={tok}"] if tok else []), capture_output=True, text=True).stdout
        ks += re.findall(r"<Key>([^<]*parquet)", s); t = re.search(r"<NextContinuationToken>([^<]+)", s)
        if not t: return ks
        tok = t[1]
def q(ks):
    f = [B + k for k in ks]
    if net == "bnbn": return f"select hash x, lower(from_address) a0, lower(to_address) b0, try_cast(value as double)/1e18 v, case when block_timestamp>1e14 then make_timestamp(block_timestamp) when block_timestamp>1e11 then make_timestamp(block_timestamp*1000) else make_timestamp(block_timestamp*1000000) end ts from read_parquet({f}) where value<>'0' and length(value)>=16 and to_address is not null"
    return f"select TRANSACTION_HASH x, lower(FROM_ADDRESS) a0, lower(coalesce(TO_ADDRESS,CREATED_ADDRESS)) b0, VALUE*{SC} v, DATETIME ts from read_parquet({f}) where VALUE>0 and coalesce(STATUS,true) and ERROR is null and lower(TYPE) not in ('delegatecall','staticcall','callcode') and coalesce(try_cast(TRANSACTION_STATUS as int),1)=1"
SC = 1
for d in days:
    ks = files(d)
    if not ks: missing.append(str(d)); continue
    if not done and net != "bnbn":   # is the amount given in ether or in its smallest unit?
        big = c.execute(f"select approx_quantile(VALUE,.5) from read_parquet('{B + ks[0]}') where VALUE>0").fetchone()[0] or 0; SC = 1e-18 if big > 1e9 else 1; print("typical amount", big, "scale", SC, flush=True)
    for t in range(5):
        try: c.execute(f"""copy (select unhex(right(case when v>0 then a else b end,40)) f, unhex(right(case when v>0 then b else a end,40)) t, 0::tinyint k, sum(abs(v)) v, count(*) n, min(ts) t0, max(ts) t1 from
            (select x, least(a0,b0) a, greatest(a0,b0) b, sum(case when a0<b0 then v else -v end) v, min(ts) ts from ({q(ks)}) where v>={MIN / 5} and length(a0)=42 and length(b0)=42 and a0<>b0 group by 1,2,3) where abs(v)>={MIN} group by 1,2) to '{D}/{d}.parquet' (format parquet, compression zstd)"""); done += 1; break
        except Exception as e: print(d, "again", str(e)[:200], flush=True); time.sleep(15 * (t + 1))
    else: sys.exit(f"could not read {d}")
if len(missing) > 2: sys.exit(f"{len(missing)} days have no file: {missing[:4]}")
c.execute(f"copy (select f,t,k,sum(v) v,sum(n)::bigint n,min(t0) t0,max(t1) t1 from read_parquet('{D}/*.parquet') group by 1,2,3) to '{out}' (format parquet, compression zstd)")
r = c.execute(f"select count(*), sum(n), sum(v), min(t0), max(t1) from read_parquet('{out}')").fetchone()
print(net, ym, "days", done, "missing", missing, "pairs", r[0], "payments", int(r[1]), "coins m", round(r[2] / 1e6, 2), str(r[3]), str(r[4]), "file MB", round(os.path.getsize(out) / 1e6), "seconds", round(time.time() - s0), flush=True)
