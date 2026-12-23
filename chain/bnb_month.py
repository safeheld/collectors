"""One month of US-dollar coin payments (USDT, USDC, BUSD, FDUSD) on BNB Chain, from the public Amazon blockchain files. Those files hold every transaction but not the events inside them, so
a payment is read from the transaction that ordered it: a direct transfer call on the coin's contract. Two outputs:
  bnb-YYYY-MM.parquet   payer, payee, coin, dollars, count, first, last (same shape as chain/eth_month.py)
  bnbo-YYYY-MM.parquet  what else each payer did that month: how many other accounts it sent anything to, and how many calls it made that were not a plain transfer
The second is what keeps the naming honest: an account is only called a customer account at an exchange when nothing else was ever done from it.
Usage: bnb_month.py YYYY-MM OUTDIR [first day] [last day]"""
import calendar, datetime as dt, os, re, subprocess, sys, time
import duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time(); os.makedirs("/tmp/d", exist_ok=True); os.makedirs(out, exist_ok=True)
COIN = {"0x55d398326f99059ff775485246999027b3197955": 1, "0x8ac76a51cc950d9822d68b83fe1ad97b32cd580d": 2, "0xe9e7cea3dedca5984780bafc599bd69add087d56": 3, "0xc5f0f7b66764f6ec8c8dff7ba683102295e16409": 4}   # all with 18 decimals
a = int(sys.argv[3]) if len(sys.argv) > 3 else 1; z = int(sys.argv[4]) if len(sys.argv) > 4 else 31
last = min(dt.date(y, m, calendar.monthrange(y, m)[1]), dt.date.today() - dt.timedelta(1)); days = [d for d in (dt.date(y, m, 1) + dt.timedelta(i) for i in range((last - dt.date(y, m, 1)).days + 1)) if a <= d.day <= z]
c = duckdb.connect(); c.execute("set memory_limit='12GB'; set temp_directory='/tmp/duck'; set threads=8; set preserve_insertion_order=false"); missing = []; n = 0
case = " ".join(f"when '{x}' then {k}" for x, k in COIN.items()); IN = ",".join(f"'{x}'" for x in COIN)
for d in days:
    t0 = time.time(); x = subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.1/bnb/transactions/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x)
    if not ks: missing.append(str(d)); continue
    for go in range(4):
        try:
            c.execute(f"""create or replace table r as select from_address f, lower(to_address) t, case when input is null or length(input)<=2 then '' else substr(input,1,138) end i, block_timestamp bt from read_parquet({[B + k for k in ks]})""") ; break
        except duckdb.Error as e:
            print("again", d, str(e)[:100], flush=True); time.sleep(10)
    else: missing.append(str(d)); continue
    rows, ts = c.execute("select count(*), max(bt) from r").fetchone(); n += rows; q = "make_timestamp(bt*1000000)" if ts < 1e11 else "make_timestamp(bt*1000)"
    c.execute(f"""create or replace table p as select unhex(right(f,40)) f, unhex(substr(i,35,40)) t, case t {case} end k, (try_cast('0x'||substr(i,107,16) as ubigint)::double*18446744073709551616.0+try_cast('0x'||substr(i,123,16) as ubigint)::double)/1e18 v, {q} ts
        from r where t in ({IN}) and substr(i,1,10)='0xa9059cbb' and length(i)=138 and substr(i,75,32)='00000000000000000000000000000000'""")
    c.execute(f"copy (select f,t,k,sum(v) v,count(*) n,min(ts) t0,max(ts) t1 from p where v>=1 and v<1e10 group by 1,2,3) to '/tmp/d/p{d}.parquet' (format parquet, compression zstd)")
    # everything each sender did: calls that are not a plain transfer, and the account anything else was sent to
    c.execute(f"""copy (select unhex(right(f,40)) f, sum((i<>'' and substr(i,1,10)<>'0xa9059cbb')::int) calls, min(case when i='' then t when substr(i,1,10)='0xa9059cbb' then '0x'||substr(i,35,40) end) d0,
        max(case when i='' then t when substr(i,1,10)='0xa9059cbb' then '0x'||substr(i,35,40) end) d1 from r where f in (select '0x'||lower(hex(f)) from p) group by 1) to '/tmp/d/o{d}.parquet' (format parquet, compression zstd)""")
    print(d, "transactions", rows, "coin payments", c.execute("select count(*), round(sum(v)) from p where v>=1 and v<1e10").fetchone(), "seconds", round(time.time() - t0), flush=True)
if len(missing) == len(days): sys.exit(f"no files for {ym}")
tag = ym if a == 1 and z == 31 else f"{ym}-{a:02d}"
c.execute(f"copy (select f,t,k,sum(v) v,sum(n)::bigint n,min(t0) t0,max(t1) t1 from read_parquet('/tmp/d/p*.parquet') group by 1,2,3) to '{out}/bnb-{tag}.parquet' (format parquet, compression zstd)")
c.execute(f"copy (select f,sum(calls)::bigint calls,min(d0) d0,max(d1) d1 from read_parquet('/tmp/d/o*.parquet') group by 1) to '{out}/bnbo-{tag}.parquet' (format parquet, compression zstd)")
r = c.execute(f"select count(*), sum(n), sum(v) from read_parquet('{out}/bnb-{tag}.parquet')").fetchone(); o = c.execute(f"select count(*), sum((calls=0)::int), sum((calls=0 and d0=d1)::int) from read_parquet('{out}/bnbo-{tag}.parquet')").fetchone()
print("bnb", tag, "days", len(days) - len(missing), "missing", missing, "transactions", n, "pairs", r[0], "payments", int(r[1]), "dollars bn", round(r[2] / 1e9, 1), "payers", o[0], "that only ever sent", o[1], "always to one account", o[2], "MB", [round(os.path.getsize(f"{out}/{f}") / 1e6) for f in sorted(os.listdir(out))], "seconds", round(time.time() - s0), flush=True)
