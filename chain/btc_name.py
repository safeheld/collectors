"""Which exchange a Bitcoin address belongs to, and which addresses have dealt with sanctioned ones, from payments alone. No person is named or looked for.
Confirmed: the address signed a payment together with an address the exchange publishes as its own (one payment needs the keys of every address that funds it).
Probable: money was swept from the address wholly into addresses the exchange publishes. The same step is then repeated from the addresses found, because every address that ever signed with one of them is under the same keys; and an address into which practically only one
exchange's customers are emptied is where that exchange collects. An address that would end up under two exchanges is given to neither.
Payments that mix many parties (several equal amounts out) are left out."""
import collections, gzip, hashlib, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb, pyarrow as pa
from concurrent.futures import ThreadPoolExecutor
own, listed = {}, {}
for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"]:
    if w["c"] == "XBT": listed[w["a"]] = w
def sh(k):
    d = store.get(f"src/chain/published/{k:02x}.jl.gz"); return [(r[0], r[1]) for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l) if "BTC" in r[2]] if d else []
with ThreadPoolExecutor(12) as ex:
    for R in ex.map(sh, range(256)): own.update(R)
c = duckdb.connect("/tmp/n.db"); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'")
c.register("p_", pa.table({"a": list(own), "ex": list(own.values())})); c.register("l_", pa.table({"a": list(listed)})); c.execute("create table p as select * from p_"); c.execute("create table l as select * from l_")
c.execute(f"create table t as select distinct on (h) * from read_parquet('{sys.argv[1]}/**/*.parquet')")
c.execute("create table i as select h, any_value(ts) ts, a, sum(v) v from (select h, ts, unnest(ia) a, unnest(iv) v from t) where a is not null group by h, a"); c.execute("create table o as select h, any_value(ts) ts, a, sum(v) v from (select h, ts, unnest(oa) a, unnest(ov) v from t) where a is not null group by h, a")
c.execute("create table mixed as select h from (select h, unnest(ov) v from t) group by h, v having count(*)>=4 and v>0")   # several equal amounts out: many parties sharing one payment
c.execute("create table k as select a, ex, 0 g from p"); c.execute("create table no_ as select a from l"); c.execute("create index ia on i(a)") if False else None
c.execute("delete from i where h in (select h from mixed)"); c.execute("create table om as select * from o where h not in (select h from mixed)")   # mixed payments are used only to see who dealt with whom, not to name
def grow(k, bar=None):   # one round: every address that signed with a known one; then every address emptied wholly into known ones
    c.execute(f"create or replace temp table s1 as select i.h, max(ex) ex from i join {k} q using(a) where q.g<=1 group by 1 having count(distinct ex)=1")
    c.execute(f"create or replace temp table n1 as select i.a, max(s1.ex) ex, count(distinct s1.ex) n from i join s1 using(h) where i.a not in (select a from {k}) and i.a not in (select a from no_) group by 1")
    c.execute("insert into no_ select a from n1 where n>1"); c.execute(f"insert into {k} select a, ex, 1 from n1 where n=1"); return c.execute("select count(*) from n1 where n=1").fetchone()[0]
def sweep(k):
    c.execute(f"create or replace temp table s2 as select o.h, max(ex) ex from om o left join {k} q on o.a=q.a and q.g<=1 group by 1 having bool_and(ex is not null) and count(distinct ex)=1")
    c.execute(f"create or replace temp table n2 as select i.a, max(s2.ex) ex, count(distinct s2.ex) n from i join s2 using(h) where i.a not in (select a from {k}) and i.a not in (select a from no_) group by 1")
    c.execute("insert into no_ select a from n2 where n>1"); c.execute(f"insert into {k} select a, ex, 2 from n2 where n=1"); return c.execute("select count(*) from n2 where n=1").fetchone()[0]
for step in range(1, 9):
    g = grow("k"); print("round", step, "signed with a known address", g, "left out as under two exchanges", c.execute("select count(*) from no_").fetchone()[0], c.execute("select ex, count(*) from k where g=1 group by 1 order by 2 desc").fetchall(), flush=True)
    if g < 200: break
print("emptied into known addresses", sweep("k"), flush=True)
for step in (1, 2):   # where do an exchange's customers get emptied to?
    new = c.execute("""with e as (select i.a f, o.a t from i join om o using(h) where i.a in (select a from k where g=2) and o.a not in (select a from k) and o.a not in (select a from no_)), n as (select e.t, k.ex, count(distinct e.f) n from e join k on e.f=k.a group by 1,2)
      select t, arg_max(ex,n), max(n), sum(n) from n group by 1 having max(n)>=300 and max(n)>=0.99*sum(n)""").fetchall()
    tot = dict(c.execute("select a, count(distinct h) from om where a in (select unnest(?)) group by 1", [[x[0] for x in new]]).fetchall()) if new else {}
    print("collecting addresses learned", [(x[1], x[2], tot.get(x[0])) for x in new[:20]], flush=True)
    if not new: break
    c.executemany("insert into k values (?,?,1)", [(x[0], x[1]) for x in new]); print("after that", grow("k"), sweep("k"), flush=True)
c.execute("""create table named as select a, any_value(k.ex) ex, any_value(k.g) g, round(sum(i.v),4) v, count(distinct i.h) n, min(i.ts) t0, max(i.ts) t1 from k join i using(a) where k.g>0 and a not in (select a from p) and a not in (select a from l) and a not in (select a from no_) group by a""")
print("payments", c.execute("select count(*) from t").fetchone()[0], "named", c.execute("select ex,g,count(*),sum(v) from named group by all order by 1,2").fetchall(), flush=True)
# the test: half of the published addresses are hidden; does signing together or sweeping find them, and under the right name?
c.execute("create table h1 as select * from p where hash(a)%2=0"); c.execute("create table k1 as select a, ex, 0 g from p where hash(a)%2=1"); c.execute("create table keep_no as select * from no_"); c.execute("delete from no_"); c.execute("insert into no_ select a from l")
for step in range(1, 9):
    if grow("k1") < 200: break
sweep("k1"); TEST = c.execute("select count(*), count(k1.a), sum((k1.ex<>h1.ex)::int) from h1 left join k1 using(a) where h1.a in (select a from i)").fetchone()
print("hidden published addresses that spent, found, under the wrong name", TEST, c.execute("select h1.ex, count(*), count(k1.a), sum((k1.ex<>h1.ex)::int) from h1 left join k1 using(a) where h1.a in (select a from i) group by 1").fetchall(), flush=True)
assert not TEST[2], "a hidden address got the wrong name: nothing stored"
c.execute("""create table x as select o.a, 'in' d, i.a lst, sum(least(i.v,o.v)) v, count(distinct o.h) n, min(o.ts) t0, max(o.ts) t1 from i join l using(a) join o using(h) where o.h not in (select h from mixed) and o.a not in (select a from l) and o.h not in (select o2.h from o o2 group by 1 having count(*)>50) group by 1,2,3
  union all select i.a, 'out', o.a, sum(least(i.v,o.v)), count(distinct o.h), min(o.ts), max(o.ts) from o join l using(a) join i using(h) where o.h not in (select h from mixed) and i.a not in (select a from l) and o.h not in (select o2.h from o o2 group by 1 having count(*)>50) group by 1,2,3""")
print("listed addresses seen", c.execute("select count(*) from l where a in (select a from i union select a from o)").fetchone()[0], "of", len(listed), "dealings", c.execute("select d,count(distinct a),count(distinct lst),round(sum(v)) from x group by 1").fetchall(), "reached", c.execute("select coalesce(p.ex,n.ex) ex,count(distinct x.lst),round(sum(x.v),1) from x left join p using(a) left join named n using(a) where d='in' and coalesce(p.ex,n.ex) is not null group by 1").fetchall(), flush=True)
D = "strftime({},'%Y-%m-%d')"
def put(kind, rows):
    S = collections.defaultdict(list)
    for r in rows: S[hashlib.sha1(r[0].encode()).hexdigest()[:2]].append(json.dumps(r))
    with ThreadPoolExecutor(8) as ex: list(ex.map(lambda k: store.put(f"src/chain/{kind}/btc/{k:02x}.jl.gz", gzip.compress(("\n".join(sorted(S[f'{k:02x}'])) + "\n").encode())), range(256)))
lo, hi = c.execute(f"select {D.format('min(ts)')},{D.format('max(ts)')} from t").fetchone(); st = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
R = c.execute(f"select a,ex,g,v,n,{D.format('t0')},{D.format('t1')} from named").fetchall(); put("named", R); store.put("src/chain/named/btc/meta.json", json.dumps({"accounts": len(R), "from": lo, "to": hi, "test": {"accounts": TEST[0], "found": TEST[1], "wrong": TEST[2] or 0, "against": "half of the addresses the exchanges publish, hidden from the method"}, "built": st}).encode())
X = c.execute(f"select a,1,d,lst,null,round(v,6),n,{D.format('t0')},{D.format('t1')} from (select *,row_number() over (partition by a order by v desc) r from x) where r<=25").fetchall(); put("exposure", X); store.put("src/chain/exposure/btc/meta.json", json.dumps({"rows": len(X), "listed": len(listed), "from": lo, "to": hi, "built": st}).encode())
print("stored", len(R), "named", len(X), "dealings", lo, hi, flush=True)
