"""One month of XRP payments on the XRP Ledger, from the public Amazon blockchain files, added up by payer and payee. Same output as chain/eth_month.py, amounts in XRP.
Counted: direct payments, cashed cheques, finished escrows and closed accounts paying out, of 1 XRP or more. Exchange trades and payments routed through the ledger's own market are left out,
because the two sides of a trade did not pay each other. Usage: xrp_month.py YYYY-MM out.parquet"""
import calendar, datetime as dt, hashlib, os, re, subprocess, sys, time
import duckdb, pyarrow as pa
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time(); D = f"/tmp/d-{ym}"; os.makedirs(D, exist_ok=True); LIM = int(os.environ.get("DAYS") or 99)
AL = "rpshnaf39wBUDNEGHJKLM4PQRST7VWXYZ2bcdeCg65jkm8oFqi1tuvAxyz"; IX = {c: i for i, c in enumerate(AL)}
def raw(a):   # the 20 bytes behind an r-address, or None if it does not check
    n = 0
    for ch in a: n = n * 58 + IX[ch]
    try: b = n.to_bytes(25, "big")
    except OverflowError: return None
    return b[1:21] if b[0] == 0 and hashlib.sha256(hashlib.sha256(b[:21]).digest()).digest()[:4] == b[21:] else None
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(1)); days = [dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)][:LIM]
c = duckdb.connect(); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'"); gb = 0; missing = []; kinds = {}
for d in days:
    ks = re.findall(r"<Key>([^<]*parquet)", subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.1/sonarx/xrp/transfers/date={d}/"], capture_output=True, text=True).stdout)
    if not ks: missing.append(str(d)); continue
    raw_ = []
    for i, k in enumerate(ks): subprocess.run(["curl", "-sf", "--retry", "8", "--retry-all-errors", "-o", f"/tmp/raw_{i}.parquet", B + k], check=True); raw_.append(f"/tmp/raw_{i}.parquet")
    gb += sum(os.path.getsize(r) for r in raw_)
    c.execute(f"""copy (select f, t, sum(v) v, count(*) n, min(ts) t0, max(ts) t1 from (select FROM_ADDRESS f, TO_ADDRESS t, VALUE v, DATETIME ts from read_parquet({raw_})
        where SYMBOL='XRP' and TRANSFER_TYPE in ('direct_payment','check_cash','escrow_finish','account_delete') and VALUE>=1 and FROM_ADDRESS<>TO_ADDRESS and regexp_full_match(FROM_ADDRESS,'r[1-9A-HJ-NP-Za-km-z]{{24,34}}') and regexp_full_match(TO_ADDRESS,'r[1-9A-HJ-NP-Za-km-z]{{24,34}}')
        qualify row_number() over (partition by TRANSACTION_HASH, TRANSFER_INDEX)=1) group by 1,2) to '{D}/{d}.parquet' (format parquet, compression zstd)""")
    for r in raw_: os.remove(r)
if len(missing) == len(days): sys.exit(f"no files for xrp {ym}")
c.execute(f"create table p as select f,t,sum(v) v,sum(n)::bigint n,min(t0) t0,max(t1) t1 from read_parquet('{D}/*.parquet') group by 1,2")
A = [r[0] for r in c.execute("select f from p union select t from p").fetchall()]; R = [raw(a) for a in A]; ok = [(a, r) for a, r in zip(A, R) if r]
c.register("a_", pa.table({"a": [a for a, _ in ok], "r": pa.array([r for _, r in ok], pa.binary())})); c.execute("create table a as select * from a_")
c.execute(f"copy (select x.r f, y.r t, 0::tinyint k, p.v, p.n, p.t0, p.t1 from p join a x on p.f=x.a join a y on p.t=y.a) to '{out}' (format parquet, compression zstd)")
r = c.execute(f"select count(*), sum(n), sum(v) from read_parquet('{out}')").fetchone()
print("xrp", ym, "days", len(days) - len(missing), "missing", missing[:5], len(missing), "read GB", round(gb / 1e9, 1), "addresses", len(A), "not valid", len(A) - len(ok), "pairs", r[0], "payments", int(r[1]), "XRP bn", round(r[2] / 1e9, 2), "file MB", round(os.path.getsize(out) / 1e6, 1), "seconds", round(time.time() - s0), flush=True)
