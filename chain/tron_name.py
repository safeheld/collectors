"""Which exchange each Tron account belongs to, worked out from USDT payments alone, by the same rule as chain/eth_name.py. No person is named or looked for.
The collecting accounts start from first-hand lists only: addresses OKX publishes as its own, and one Binance reserve address. An OKX customer account that OKX itself
publishes shows where OKX sweeps the money, so its collecting accounts are read from the payments.
Usage: tron_name.py DIR-WITH-PARQUET"""
import collections, gzip, hashlib, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb
from concurrent.futures import ThreadPoolExecutor
AL = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"; IX = {c: i for i, c in enumerate(AL)}
def raw(a):   # T-address to its 20 bytes, checksum tested
    n = 0
    for ch in a: n = n * 58 + IX[ch]
    b = n.to_bytes(25, "big"); assert hashlib.sha256(hashlib.sha256(b[:21]).digest()).digest()[:4] == b[21:] and b[0] == 0x41; return b[1:21]
def taddr(b):
    p = b"\x41" + b; n = int.from_bytes(p + hashlib.sha256(hashlib.sha256(p).digest()).digest()[:4], "big"); s = ""
    while n: n, r = divmod(n, 58); s = AL[r] + s
    return s
own = []
def shard(k):
    d = store.get(f"src/chain/published/{k:02x}.jl.gz"); return [json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l] if d else []
with ThreadPoolExecutor(12) as ex:
    for R in ex.map(shard, range(256)):
        for a, who, *_ in R:
            if len(a) == 34 and a[0] == "T":
                try: own.append((raw(a), who))
                except (AssertionError, KeyError, OverflowError): pass
print("Tron addresses published first-hand", len(own), flush=True); assert len(own) > 100_000
c = duckdb.connect("/tmp/n.db"); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'; set preserve_insertion_order=false")
import pyarrow as pa
c.register("pub_", pa.table({"a": pa.array([x[0] for x in own], pa.binary()), "ex": [x[1] for x in own]})); c.execute("create table pub as select distinct a,ex from pub_")
c.execute(f"create table e as select f,t,sum(v) v,sum(n) n,min(t0) t0,max(t1) t1 from read_parquet('{sys.argv[1]}/**/*.parquet') group by 1,2"); print("paying pairs", c.execute("select count(*),sum(n),sum(v) from e").fetchone(), flush=True)
# collecting accounts of an exchange: paid by many of the accounts it publishes as its own, and hardly ever a mere customer account itself
c.execute("""create table s as select t a, max(p.ex) ex, count(*) np from e join pub p on f=p.a group by 1 having count(*)>=200""")
c.execute("insert into s select ?, 'binance', 0 where not exists (select 1 from s where a=?)", [raw("TV6MuMXfmLbBqPZvBHdwFsDnQeVfnmiuSi")] * 2)
tot = dict(c.execute("select t,count(*) from e where t in (select a from s) group by 1").fetchall())
for a, ex, np in c.execute("select a,ex,np from s order by np desc").fetchall(): print("collecting", taddr(a), ex, "paid by published accounts", np, "of payers", tot.get(a), "published itself", bool(c.execute("select 1 from pub where a=?", [a]).fetchone()), flush=True)
# an account that takes money from everybody (a bridge, a shop) is not a collecting account: it must be the exchange's own, by its own list
c.execute("delete from s where np>0 and a not in (select a from pub)")
# One secret key gives the same 20 bytes on Ethereum and on Tron. An account already matched to an exchange on Ethereum therefore shows who controls its twin here.
# Half of the twins teach which Tron accounts are collecting accounts; the other half are kept back as a test.
def shard_eth(k):
    d = store.get(f"src/chain/named/eth/{k:02x}.jl.gz"); return [(bytes.fromhex(r[0]), r[1]) for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l)] if d else []
import csv, io
ce = [(bytes.fromhex(r["address"][2:]), r["exchange"]) for r in csv.DictReader(io.StringIO(store.get("src/chain/collecting_eth.csv").decode()))] + [(bytes.fromhex(a), x) for a, x, _ in json.loads(store.get("src/chain/collecting_eth_learned.json") or b"[]")]
c.execute("create table act as select distinct f a from e"); c.execute("create table tw(a blob, ex varchar)")
with ThreadPoolExecutor(8) as ex:
    for k in range(0, 256, 16):
        L = [x for R in ex.map(shard_eth, range(k, k + 16)) for x in R]
        if L: c.register("tw_", pa.table({"a": pa.array([x[0] for x in L], pa.binary()), "ex": [x[1] for x in L]})); c.execute("insert into tw select tw_.a, tw_.ex from tw_ where a in (select a from act)"); c.unregister("tw_")
print("Ethereum customer accounts with an active twin on Tron", c.execute("select ex,count(*) from tw group by 1 order by 2 desc").fetchall(), flush=True)
c.execute("create table sc(a blob, ex varchar)"); c.executemany("insert into sc values (?,?)", ce)
print("collecting accounts with a twin on Tron", c.execute("select ex,count(*) from sc where a in (select t from e) group by 1 order by 2 desc").fetchall(), flush=True)
c.execute("create table known as select a, any_value(ex) ex from (select a,ex from tw where hash(a)%2=1 union all select a,ex from pub where a in (select a from act) and hash(a)%2=1) group by a having count(distinct ex)=1")
c.execute("create table tot_ as select t,count(*) n from e group by 1 having count(*)>=100")
for step in (1, 2, 3):
    got = c.execute("""with k as (select e.t, known.ex, count(*) n from e join known on e.f=known.a where e.t not in (select a from s) group by 1,2)
      select k.t, arg_max(k.ex,k.n), max(k.n), sum(k.n), any_value(tot_.n) from k join tot_ using(t) group by 1 having max(k.n)>=30 order by 3 desc""").fetchall()
    print("pass", step, "accounts paid by 30 or more known customers", len(got), flush=True)
    for a, x, m, k, n in got[:40]: print("candidate", taddr(bytes(a)), x, m, "of known", k, "of all payers", n, flush=True)
    new = [(a, x, m) for a, x, m, k, n in got if m >= (50 if step == 1 else 300) and m >= 0.98 * k]
    for a, x, m in new: print("collecting account learned", x, taddr(bytes(a)), m, flush=True)
    if new: c.executemany("insert into s values (?,?,?)", new)
    c.execute("create or replace table o as select f a,count(distinct coalesce(s.ex,'?')) nx,max(s.ex) ex,bool_and(s.ex is not null) ok,sum(v) vo,max(t1) lo from e left join s on t=s.a group by 1")
    c.execute("create or replace table i as select t a,sum(v) vi,sum(case when s.ex is null then v else 0 end) vext,count(*) np,min(t0) fi from e left join s on f=s.a group by 1")
    c.execute("""create or replace table named as select o.a,ex,vo,vi,np,fi,lo, case when vo between vi*0.9 and vi*1.001 then 1 else 2 end g from o join i using(a) where ok and nx=1 and vext>0 and o.a not in (select a from s) and np<20000""")
    print("pass", step, "accounts", c.execute("select count(*) from named").fetchone()[0], flush=True)
    if not new: break
    c.execute("create or replace table known as select a, ex from named where g=1")
print("test on the twins kept back: named, right, wrong", c.execute("select t.ex, count(*), sum((n.ex=t.ex)::int), sum((n.ex<>t.ex)::int) from named n join tw t using(a) where hash(t.a)%2=0 group by 1 order by 2 desc").fetchall(), flush=True)
TEST = c.execute("select count(*), sum((n.ex=t.ex)::int), sum((n.ex<>t.ex)::int), count(distinct t.ex) from named n join tw t using(a) where hash(t.a)%2=0").fetchone(); print("test total", TEST, flush=True)
print("published by an exchange and matched by the rule", c.execute("select count(*), sum((n.ex=p.ex)::int), sum((n.ex<>p.ex)::int) from named n join pub p using(a)").fetchone(), flush=True)
print("by service", c.execute("select ex,sum((g=1)::int),sum((g=2)::int),round(sum(vo)/1e9,1) from named group by 1 order by 2 desc").fetchall(), flush=True)
# the test: hide half of the published customer accounts from the choice of collecting accounts, then see what name the rule gives the hidden half
c.execute("create table hid as select * from pub where hash(a)%2=0"); c.execute("create table s2 as select t a, max(p.ex) ex from e join pub p on f=p.a where hash(p.a)%2=1 group by 1 having count(*)>=100"); c.execute("delete from s2 where a not in (select a from pub where hash(a)%2=1) and a not in (select a from s)")
print("hidden half: active accounts, all payments out to one known exchange, given the right name", c.execute("""with x as (select f a, count(distinct coalesce(s2.ex,'?')) nx, max(s2.ex) ex, bool_and(s2.ex is not null) ok from e left join s2 on t=s2.a where f in (select a from hid) and f not in (select a from s2) group by 1)
  select count(*), sum((ok and nx=1)::int), sum((ok and nx=1 and x.ex=h.ex)::int) from x join hid h using(a)""").fetchone(), flush=True)
def out(k):
    R = [[taddr(r[0]), *r[1:]] for r in c.cursor().execute("select a,ex,g,round(vi),round(vo),np,strftime(fi,'%Y-%m-%d'),strftime(lo,'%Y-%m-%d') from named where substr(lower(hex(a)),1,2)=? order by 1", [f"{k:02x}"]).fetchall()]
    store.put(f"src/chain/named/tron/{k:02x}.jl.gz", gzip.compress(("\n".join(json.dumps(r) for r in R) + "\n").encode())); return len(R)
with ThreadPoolExecutor(4) as ex: n = sum(ex.map(out, range(256)))
lo, hi = c.execute("select strftime(min(t0),'%Y-%m-%d'),strftime(max(t1),'%Y-%m-%d') from e").fetchone()
store.put("src/chain/collecting_tron_learned.json", json.dumps([[bytes(a).hex(), x] for a, x in c.execute("select a,ex from s").fetchall()]).encode())
store.put("src/chain/named/tron/meta.json", json.dumps({"accounts": n, "from": lo, "to": hi, "services": [x[0] for x in c.execute("select distinct ex from named").fetchall()], "test": {"accounts": TEST[0], "right": TEST[1], "wrong": TEST[2], "exchanges": TEST[3], "against": "accounts matched on Ethereum that share a key, kept out of the matching"}, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()); print("stored", n, lo, hi, flush=True)
sys.path.insert(0, os.path.dirname(__file__)); import exposure
def r20(a): assert len(a) == 34 and a[0] == "T"; return raw(a)
exposure.run(c, store, "tron", r20, lambda b: taddr(bytes(b)))
