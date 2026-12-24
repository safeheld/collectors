"""Which exchange each Ethereum account belongs to, worked out from payments alone. An exchange gives every customer a paying-in account and sweeps the money
into one collecting account. An account whose every payment out goes to one exchange's collecting accounts, after money came in from outside, is a customer
account at that exchange. No person is named or looked for.
With "arb", "base" or "bnb" as the second word it does the same for Arbitrum, Base and BNB Chain. An exchange holds the same address on all three, so it starts from every collecting
account known on Ethereum and from the addresses the exchanges publish as their own; an address must really collect from many there before it counts.
Confirmed: what came in went out within the period. Probable: every payment out goes to one exchange, but part of the money is older or still there."""
import collections, csv, gzip, io, json, os, sys, time
sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "obliged_entities"), os.path.dirname(os.path.abspath(__file__))]; import store, duckdb, notown
from concurrent.futures import ThreadPoolExecutor
src = sys.argv[1]; CH = sys.argv[2] if len(sys.argv) > 2 else "eth"; coll = list(csv.DictReader(io.StringIO(store.get("src/chain/collecting_eth.csv").decode()))); ok = {r[0] for r in notown.drop("eth", [(r["address"], r["exchange"]) for r in coll])}; coll = [r for r in coll if r["address"] in ok]; print("collecting accounts", len(coll), flush=True)
c = duckdb.connect("/tmp/n.db"); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'; set preserve_insertion_order=false")
c.execute("create table s(a blob, ex varchar)"); c.executemany("insert into s values (unhex(?),?)", [(r["address"][2:], r["exchange"]) for r in coll])
def pubk(k):
    d = store.get(f"src/chain/published/{k:02x}.jl.gz"); return [(bytes.fromhex(r[0][2:]), r[1]) for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l) if r[0].startswith("0x") and len(r[0]) == 42] if d else []
with ThreadPoolExecutor(12) as ex: PB = [x for R in ex.map(pubk, range(256)) for x in R]
c.execute("create table pb(a blob, ex varchar)"); PB and c.executemany("insert into pb values (?,?)", PB)
if CH != "eth":
    L = notown.drop("eth", json.loads(store.get("src/chain/collecting_eth_learned.json"))); c.executemany("insert into s select unhex(?),? where not exists (select 1 from s where a=unhex(?))", [(a, x, a) for a, x, _ in L])
import glob
files = sorted(glob.glob(src + f"/**/{CH}-*.parquet", recursive=True)); year = lambda f: os.path.basename(f)[len(CH) + 1:len(CH) + 5]; Y = sorted({year(f) for f in files}); print("months", len(files), "years", Y, flush=True)
# exchanges replace their collecting accounts, so each year is matched on its own; within a year new collecting accounts are learned from the customers of the year after
if CH != "eth":
    c.execute("insert into s select p.a, p.ex from pb p join (select t from read_parquet(?) group by 1 having count(distinct f)>=300) x on x.t=p.a where p.a not in (select a from s)", [files])
    c.execute("delete from s where a not in (select t from read_parquet(?) group by 1 having count(distinct f)>=20)", [files]); 
    def en(k): d = store.get(f"src/chain/named/eth/{k:02x}.jl.gz"); return [(bytes.fromhex(r[0]), r[1], r[2]) for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l)] if d else []
    import pyarrow as pa
    c.execute("create table en(a blob, ex varchar, g int)")
    for z in range(0, 256, 16):
        with ThreadPoolExecutor(8) as ex: R = [x for L in ex.map(en, range(z, z + 16)) for x in L]
        c.register("r_", pa.table({"a": pa.array([x[0] for x in R], pa.binary()), "ex": [x[1] for x in R], "g": [x[2] for x in R]})); c.execute("insert into en select * from r_"); c.unregister("r_")
    # where the customers Ethereum already showed send their money here: an account practically only one exchange's customers pay is where that exchange collects
    got = c.execute("""with k as (select e.t, en.ex, count(distinct e.f) n from read_parquet(?) e join en on e.f=en.a where en.g=1 and e.t not in (select a from s) and e.t not in (select a from en) group by 1,2)
      select t, arg_max(ex,n), max(n), sum(n) from k group by 1 having max(n)>=300 and max(n)>=0.99*sum(n)""", [files]).fetchall(); got = notown.drop(CH, got); print("collecting accounts learned from Ethereum's customers", dict(collections.Counter(x[1] for x in got)), flush=True)
    if got: c.executemany("insert into s values (?,?)", [(x[0], x[1]) for x in got])
    print("collecting accounts in use on", CH, c.execute("select ex,count(*) from s group by 1 order by 2 desc").fetchall(), flush=True)
FIL = ""
if CH == "bnb":   # the files there hold every transaction, so the rule is stricter: the account never did anything but send, and never sent anything of any kind to anybody but that exchange
    c.execute(f"create table ob as select f, unhex(substr(min(d0),3)) d0, unhex(substr(max(d1),3)) d1 from read_parquet('{src}/**/bnbo-*.parquet') group by f having sum(calls)=0")
    c.execute("create view act as select ob.f from ob join s s1 on ob.d0=s1.a join s s2 on ob.d1=s2.a where s1.ex=s2.ex"); FIL = " and o.a in (select f from act)"; print("payers that only ever sent", c.execute("select count(*) from ob").fetchone()[0], flush=True)
c.execute("create table ny(a blob, ex varchar, g int, vi double, vo double, np bigint, fi timestamp, lo timestamp, y varchar)"); c.execute("create table sy as select a, ex, 'given' y from s")
for y in reversed(Y):
    c.execute("create or replace table e as select f,t,sum(v) v,sum(n) n,min(t0) t0,max(t1) t1 from read_parquet(?) group by 1,2", [[f for f in files if year(f) == y]])
    for step in range(2):
        c.execute("create or replace table o as select f a,count(distinct coalesce(s.ex,'?')) nx,max(s.ex) ex,bool_and(s.ex is not null) ok,sum(v) vo,max(t1) lo from e left join s on t=s.a group by 1")
        c.execute("create or replace table i as select t a,sum(v) vi,sum(case when s.ex is null then v else 0 end) vext,count(*) np,min(t0) fi from e left join s on f=s.a group by 1")
        c.execute("""create or replace table nm as select o.a,ex,case when vo between vi*0.9 and vi*1.001 then 1 else 2 end g,vi,vo,np,fi,lo from o join i using(a) where ok and nx=1 and vext>0 and o.a not in (select a from s) and np<20000""" + FIL)
        if step: break
        # a collecting account not seen before: at least 300 accounts already known as customers of one exchange paid it, and none known as another's; most of its money is swept straight on or held by that exchange
        c.execute("create or replace table known as select a, any_value(ex) ex from (select a, ex from nm where g=1 union all select a, ex from ny where g=1) group by a having count(distinct ex)=1")
        got = c.execute("""select e.t, max(k.ex), count(*) n, count(distinct k.ex) d from e join known k on e.f=k.a where e.t not in (select a from s) and e.t not in (select a from known) group by 1 having n>=300 and d=1""").fetchall()
        tot = dict(c.execute("select t, count(*) from e where t in (select unnest(?::blob[])) group by 1", [[r[0] for r in got]]).fetchall()) if got else {}
        new = notown.drop(CH, [(r[0], r[1]) for r in got if r[2] >= 0.35 * tot.get(r[0], 1e9)])
        for a, x in new: print(y, "collecting account learned", x, bytes(a).hex()[:10], [r[2] for r in got if r[0] == a][0], "of", tot[a], flush=True)
        if not new: break
        c.executemany("insert into s values (?,?)", new); c.executemany("insert into sy values (?,?,?)", [(a, x, y) for a, x in new])
    c.execute("insert into ny select *, ? from nm", [y]); print(y, "pairs", c.execute("select count(*),sum(n),sum(v) from e").fetchone(), "confirmed", c.execute("select count(*) from nm where g=1").fetchone()[0], "probable", c.execute("select count(*) from nm where g=2").fetchone()[0], flush=True)
c.execute("create or replace table known as select a, any_value(ex) ex from ny group by a having count(distinct ex)=1")
# the whole history decides. A year on its own can mistake a personal account that used one exchange that year for a customer account at it; so the years only serve to find the older collecting accounts
if CH == "bnb":   # too many payments for one machine: only those of accounts that passed in at least one year, and those around accounts on a sanctions list, are read whole
    c.execute("drop table if exists e; drop table if exists o; drop table if exists i; create table cand(a blob)"); c.execute("insert into cand select distinct a from ny")
    ls = [bytes.fromhex(w["a"][2:]) for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"] if w["a"].startswith("0x") and len(w["a"]) == 42]; c.execute("create table lw(a blob)"); c.executemany("insert into lw values (?)", [(x,) for x in set(ls)])
    c.execute("insert into cand select distinct x from (select f x from read_parquet(?) where t in (select a from lw) union select t from read_parquet(?) where f in (select a from lw) union select a from lw) where x not in (select a from cand) and x not in (select a from s)", [files, files]); print("accounts read whole", c.execute("select count(*) from cand").fetchone()[0], flush=True)
    c.execute("create table e(f blob, t blob, v double, n hugeint, t0 timestamp, t1 timestamp)")
    for z in range(8): c.execute("insert into e select f,t,sum(v),sum(n),min(t0),max(t1) from read_parquet(?) where hash(f)%8=? and (f in (select a from cand) or t in (select a from cand)) group by 1,2", [files, z]); print("part", z + 1, c.execute("select count(*) from e").fetchone()[0], flush=True)
else: c.execute("create or replace table e as select f,t,sum(v) v,sum(n) n,min(t0) t0,max(t1) t1 from read_parquet(?) group by 1,2", [files])
c.execute("create table tot as select t, count(*) n from e group by 1 having count(*)>=100")
for step in (1, 2):   # the second pass starts from the customers the first one found
    got = c.execute("""with k as (select e.t, known.ex, count(*) n from e join known on e.f=known.a where e.t not in (select a from s) group by 1,2)   -- an older collecting account may itself have been emptied into the exchange, so it can look like a customer
  
      select k.t, arg_max(k.ex,k.n), max(k.n), sum(k.n), any_value(tot.n) from k join tot using(t) group by 1 having max(k.n)>=100 order by 3 desc""").fetchall()
    print("accounts paid by 100 or more known customers", len(got), flush=True)
    for a, x, m, k, n in got[:60]: print("candidate", bytes(a).hex()[:10], x, m, "of known", k, "of all payers", n, flush=True)
    new = notown.drop(CH, [(a, x, "full") for a, x, m, k, n in got if m >= 300 and m >= 0.99 * k])   # practically every known customer paying it belongs to one exchange
    for a, x, _ in new: print("collecting account learned", x, bytes(a).hex()[:10], flush=True)
    if new: c.executemany("insert into sy values (?,?,?)", new); c.executemany("insert into s values (?,?)", [(a, x) for a, x, _ in new])
    c.execute("create or replace table o as select f a,count(distinct coalesce(s.ex,'?')) nx,max(s.ex) ex,bool_and(s.ex is not null) ok,sum(v) vo,max(t1) lo from e left join s on t=s.a group by 1")
    c.execute("create or replace table i as select t a,sum(v) vi,sum(case when s.ex is null then v else 0 end) vext,count(*) np,min(t0) fi from e left join s on f=s.a group by 1")
    c.execute("""create or replace table named as select o.a,ex,case when vo between vi*0.9 and vi*1.001 then 1 else 2 end g,vi,vo,np,fi,lo from o join i using(a) where ok and nx=1 and vext>0 and o.a not in (select a from s) and np<20000""" + FIL)
    print("pass", step, "accounts", c.execute("select count(*) from named").fetchone()[0], flush=True)
    if step == 1: c.execute("create table yk as select * from known")
    if not new: break
    if step == 1: c.execute("create or replace table known as select a, ex from named where g=1")
print("matched in one year, not over the whole history, left out", c.execute("select k.ex, count(*) from yk k where k.a not in (select a from named) group by 1 order by 2 desc").fetchall(), flush=True)
print("different exchange in a single year", c.execute("select count(*) from yk k join named n using(a) where k.ex<>n.ex").fetchone()[0], flush=True)
for g, n, v in c.execute("select g,count(*),sum(vo) from named group by 1 order by 1").fetchall(): print("confirmed" if g == 1 else "probable", n, "dollars bn", round(v / 1e9, 1), flush=True)
print("by service", c.execute("select ex,sum((g=1)::int),sum((g=2)::int) from named group by 1 order by 2 desc").fetchall(), flush=True)
# the test against OKX's own published list, which plays no part in the matching
TEST = c.execute("select count(*), sum((n.ex=p.ex)::int), sum((n.ex<>p.ex)::int) from named n join pb p using(a)").fetchone(); print("published by an exchange and matched by the rule", TEST, "learned collecting accounts on that list", c.execute("select count(*), sum((p.ex=sy.ex)::int) from sy join pb p using(a) where y<>'given'").fetchone(), flush=True)
BOTH = None
if CH != "eth":   # an address is one account on every blockchain of this kind: does what is seen here agree with the name Ethereum gave it?
    BOTH = c.execute("select count(*), sum((n.ex=en.ex)::int), sum((n.ex<>en.ex)::int) from named n join en using(a)").fetchone(); print("named on Ethereum and here: accounts, same exchange, different exchange", BOTH, flush=True)
    print("named on Ethereum and paid out here", c.execute("select count(*), sum(ok::int) from o join en using(a) where o.a not in (select a from s)").fetchone(), flush=True)
    print("of those, paid somebody other than an exchange here", c.execute("select en.ex, en.g, count(*), round(sum(vo)) from o join en using(a) where not ok and o.a not in (select a from s) group by 1,2 order by 3 desc limit 12").fetchall(), flush=True)
    print("whom they paid", c.execute("select substr(lower(hex(e.t)),1,10), count(distinct e.f) n, max(en.ex), count(distinct en.ex) from e join en on e.f=en.a where e.t not in (select a from s) and e.f not in (select a from s) group by 1 order by 2 desc limit 15").fetchall(), flush=True)
store.put(f"src/chain/collecting_{CH}_learned.json", json.dumps([[bytes(a).hex(), x, y] for a, x, y in c.execute("select a,ex,y from sy where y<>'given'" if CH == "eth" else "select a,ex,'full' from s").fetchall()]).encode())
if CH != "bnb": c.execute("drop table e"); c.execute(f"create view e as select f,t,v,n,t0,t1 from read_parquet('{src}/**/{CH}-*.parquet')")
def out(k):
    R = c.cursor().execute("select lower(hex(a)),ex,g,round(vi),round(vo),np,strftime(fi,'%Y-%m-%d'),strftime(lo,'%Y-%m-%d') from named where substr(lower(hex(a)),1,2)=? order by 1", [f"{k:02x}"]).fetchall()
    store.put(f"src/chain/named/{CH}/{k:02x}.jl.gz", gzip.compress(("\n".join(json.dumps(r) for r in R) + "\n").encode())); return len(R)
with ThreadPoolExecutor(4) as ex: n = sum(ex.map(out, range(256)))
lo, hi = c.execute("select strftime(min(t0),'%Y-%m-%d'),strftime(max(t1),'%Y-%m-%d') from e").fetchone()
store.put(f"src/chain/named/{CH}/meta.json", json.dumps({"accounts": n, "from": lo, "to": hi, "programs": True, "collecting_accounts": c.execute("select count(*) from s").fetchone()[0], "services": [x[0] for x in c.execute("select distinct ex from named order by 1").fetchall()], "test": {"accounts": TEST[0], "right": TEST[1] or 0, "wrong": TEST[2] or 0, "against": "accounts the exchanges publish as their own"}, "also_named_on_ethereum": {"accounts": BOTH[0], "same": BOTH[1] or 0, "different": BOTH[2] or 0} if BOTH else None, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()); print("stored", n, lo, hi, flush=True)
sys.path.insert(0, os.path.dirname(__file__)); import exposure, re
def r20(a): assert re.fullmatch(r"0x[0-9a-fA-F]{40}", a); return bytes.fromhex(a[2:])
exposure.run(c, store, CH, r20, lambda b: bytes(b).hex())
