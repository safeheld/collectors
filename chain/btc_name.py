"""Which exchange a Bitcoin address belongs to, and which addresses have dealt with sanctioned ones, from payments alone. No person is named or looked for.
Confirmed: the address signed a payment together with an address the exchange publishes as its own (one payment needs the keys of every address that funds it).
Probable: money was swept from the address wholly into addresses the exchange publishes. Payments that mix many parties (several equal amounts out) are left out."""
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
c.execute("create table sg as select i.h, max(ex) ex, count(distinct ex) n from i join p using(a) where i.h not in (select h from mixed) group by 1 having n=1")
c.execute("create table sw as select o.h, max(ex) ex from o left join p using(a) where o.h not in (select h from mixed) group by 1 having bool_and(ex is not null) and count(distinct ex)=1")
c.execute("""create table named as select a, max(ex) ex, min(g) g, round(sum(v),4) v, count(distinct h) n, min(ts) t0, max(ts) t1 from (select i.a, sg.ex, 1 g, i.v, i.h, i.ts from i join sg using(h) union all select i.a, sw.ex, 2, i.v, i.h, i.ts from i join sw using(h) where i.h not in (select h from sg))
  where a not in (select a from p) and a not in (select a from l) group by a having count(distinct ex)=1""")
print("payments", c.execute("select count(*) from t").fetchone()[0], "named", c.execute("select ex,g,count(*),sum(v) from named group by all order by 1,2").fetchall(), flush=True)
# the test: half of the published addresses are hidden; does signing together or sweeping find them, and under the right name?
c.execute("create table h1 as select * from p where hash(a)%2=0"); c.execute("create table k1 as select i.h, max(ex) ex from i join (select * from p where hash(a)%2=1) q using(a) where i.h not in (select h from mixed) group by 1")
print("hidden published addresses that spent", c.execute("select count(distinct a) from i where a in (select a from h1)").fetchone()[0], "found by signing together", c.execute("select count(distinct i.a), count(distinct case when h1.ex<>k1.ex then i.a end) from i join k1 using(h) join h1 using(a)").fetchone(), flush=True)
c.execute("""create table x as select o.a, 'in' d, i.a lst, sum(least(i.v,o.v)) v, count(distinct o.h) n, min(o.ts) t0, max(o.ts) t1 from i join l using(a) join o using(h) where o.h not in (select h from mixed) and o.a not in (select a from l) and o.h not in (select o2.h from o o2 group by 1 having count(*)>50) group by 1,2,3
  union all select i.a, 'out', o.a, sum(least(i.v,o.v)), count(distinct o.h), min(o.ts), max(o.ts) from o join l using(a) join i using(h) where o.h not in (select h from mixed) and i.a not in (select a from l) and o.h not in (select o2.h from o o2 group by 1 having count(*)>50) group by 1,2,3""")
print("listed addresses seen", c.execute("select count(*) from l where a in (select a from i union select a from o)").fetchone()[0], "of", len(listed), "dealings", c.execute("select d,count(distinct a),count(distinct lst),round(sum(v)) from x group by 1").fetchall(), "reached", c.execute("select coalesce(p.ex,n.ex) ex,count(distinct x.lst),round(sum(x.v),1) from x left join p using(a) left join named n using(a) where d='in' and coalesce(p.ex,n.ex) is not null group by 1").fetchall(), flush=True)
D = "strftime({},'%Y-%m-%d')"
def put(kind, rows):
    S = collections.defaultdict(list)
    for r in rows: S[hashlib.sha1(r[0].encode()).hexdigest()[:2]].append(json.dumps(r))
    with ThreadPoolExecutor(8) as ex: list(ex.map(lambda k: store.put(f"src/chain/{kind}/btc/{k:02x}.jl.gz", gzip.compress(("\n".join(sorted(S[f'{k:02x}'])) + "\n").encode())), range(256)))
lo, hi = c.execute(f"select {D.format('min(ts)')},{D.format('max(ts)')} from t").fetchone(); st = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
R = c.execute(f"select a,ex,g,v,n,{D.format('t0')},{D.format('t1')} from named").fetchall(); put("named", R); store.put("src/chain/named/btc/meta.json", json.dumps({"accounts": len(R), "from": lo, "to": hi, "built": st}).encode())
X = c.execute(f"select a,1,d,lst,null,round(v,6),n,{D.format('t0')},{D.format('t1')} from (select *,row_number() over (partition by a order by v desc) r from x) where r<=25").fetchall(); put("exposure", X); store.put("src/chain/exposure/btc/meta.json", json.dumps({"rows": len(X), "listed": len(listed), "from": lo, "to": hi, "built": st}).encode())
print("stored", len(R), "named", len(X), "dealings", lo, hi, flush=True)
