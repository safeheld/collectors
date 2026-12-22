"""Which exchange each Ethereum account belongs to, worked out from payments alone. An exchange gives every customer a paying-in account and sweeps the money
into one collecting account. An account whose every payment out goes to one exchange's collecting accounts, after money came in from outside, is a customer
account at that exchange. No person is named or looked for.
Confirmed: what came in went out within the period. Probable: every payment out goes to one exchange, but part of the money is older or still there."""
import collections, csv, gzip, io, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb
from concurrent.futures import ThreadPoolExecutor
src = sys.argv[1]; coll = list(csv.DictReader(io.StringIO(store.get("src/chain/collecting_eth.csv").decode()))); print("collecting accounts", len(coll), flush=True)
c = duckdb.connect("/tmp/n.db"); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'; set preserve_insertion_order=false")
c.execute("create table s(a blob, ex varchar)"); c.executemany("insert into s values (unhex(?),?)", [(r["address"][2:], r["exchange"]) for r in coll])
c.execute(f"create table e as select f,t,sum(v) v,sum(n) n,min(t0) t0,max(t1) t1 from read_parquet('{src}/**/*.parquet') group by 1,2"); print("paying pairs", c.execute("select count(*),sum(n),sum(v) from e").fetchone(), flush=True)
c.execute("""create table o as select f a,count(distinct coalesce(s.ex,'?')) nx,max(s.ex) ex,bool_and(s.ex is not null) ok,sum(v) vo,max(t1) lo from e left join s on t=s.a group by 1""")
c.execute("""create table i as select t a,sum(v) vi,sum(case when s.ex is null then v else 0 end) vext,count(*) np,min(t0) fi from e left join s on f=s.a group by 1""")
c.execute("""create table named as select o.a,ex,vo,vi,np,fi,lo, case when vo between vi*0.9 and vi*1.001 then 1 else 2 end g from o join i using(a)
  where ok and nx=1 and vext>0 and o.a not in (select a from s) and np<20000""")
for g, n, v in c.execute("select g,count(*),sum(vo) from named group by 1 order by 1").fetchall(): print("confirmed" if g == 1 else "probable", n, "dollars bn", round(v / 1e9, 1), flush=True)
print("by service", c.execute("select ex,sum((g=1)::int),sum((g=2)::int) from named group by 1 order by 2 desc").fetchall(), flush=True)
# does the answer hold when only half the period is read?
mid = c.execute("select to_timestamp((epoch(min(t0))+epoch(max(t1)))/2)::timestamp from e").fetchone()[0]
print("same account, two halves", c.execute("""with h as (select f a, (t0>=?) late, coalesce(s.ex,'?') ex from e left join s on t=s.a where f in (select a from named where g=1)), x as (select a,late,min(ex) ex from h group by 1,2)
  select count(*), sum((p.ex<>q.ex)::int) from x p join x q on p.a=q.a and p.late<q.late""", [mid]).fetchone(), flush=True)
def out(k):
    R = c.cursor().execute("select lower(hex(a)),ex,g,round(vi),round(vo),np,strftime(fi,'%Y-%m-%d'),strftime(lo,'%Y-%m-%d') from named where substr(lower(hex(a)),1,2)=? order by 1", [f"{k:02x}"]).fetchall()
    store.put(f"src/chain/named/eth/{k:02x}.jl.gz", gzip.compress(("\n".join(json.dumps(r) for r in R) + "\n").encode())); return len(R)
with ThreadPoolExecutor(4) as ex: n = sum(ex.map(out, range(256)))
lo, hi = c.execute("select strftime(min(t0),'%Y-%m-%d'),strftime(max(t1),'%Y-%m-%d') from e").fetchone()
store.put("src/chain/named/eth/meta.json", json.dumps({"accounts": n, "from": lo, "to": hi, "collecting_accounts": len(coll), "services": sorted({r["exchange"] for r in coll}), "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()); print("stored", n, lo, hi, flush=True)
sys.path.insert(0, os.path.dirname(__file__)); import exposure, re
def r20(a): assert re.fullmatch(r"0x[0-9a-fA-F]{40}", a); return bytes.fromhex(a[2:])
exposure.run(c, store, "eth", r20, lambda b: bytes(b).hex())
