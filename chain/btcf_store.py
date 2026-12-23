"""Puts the months of chain/btcf_text.py together with what was already held for earlier years, and stores the lookup. An address the two sources give to different exchanges is dropped. Usage: btcf_store.py DIR names.json"""
import collections, gzip, hashlib, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb, pyarrow as pa
from concurrent.futures import ThreadPoolExecutor
J = json.load(open(sys.argv[2])); assert not J["test"][2] and J["test"][1] > 0.9 * J["test"][0], J["test"]
c = duckdb.connect("/tmp/s.db"); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'")
c.execute(f"create table m as select a, any_value(ex) ex, any_value(g) g, round(sum(v),4) v, sum(n)::bigint n, strftime(min(t0),'%Y-%m-%d') t0, strftime(max(t1),'%Y-%m-%d') t1 from read_parquet('{sys.argv[1]}/**/btct-*.parquet') group by a")
print("addresses read", c.execute("select ex, g, count(*), round(sum(v)) from m group by all order by 3 desc").fetchall(), flush=True)
def old(k): d = store.get(f"src/chain/named/btc/{k:02x}.jl.gz"); return [json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l] if d else []
with ThreadPoolExecutor(12) as ex: O = [x for R in ex.map(old, range(256)) for x in R]
c.register("o_", pa.table({n: [r[i] for r in O] for i, n in enumerate(("a", "ex", "g", "v", "n", "t0", "t1"))})); c.execute("create table o as select * from o_"); del O
print("held before", c.execute("select count(*) from o").fetchone()[0], "in both, same exchange, different", c.execute("select count(*), sum((o.ex=m.ex)::int), sum((o.ex<>m.ex)::int) from o join m using(a)").fetchone(), flush=True)
c.execute("""create table f as select coalesce(m.a,o.a) a, coalesce(m.ex,o.ex) ex, least(coalesce(m.g,9),coalesce(o.g,9)) g, greatest(coalesce(m.v,0),coalesce(o.v,0)) v, greatest(coalesce(m.n,0),coalesce(o.n,0)) n, least(coalesce(m.t0,'9'),coalesce(o.t0,'9')) t0, greatest(coalesce(m.t1,'0'),coalesce(o.t1,'0')) t1 from m full join o using(a) where m.ex is null or o.ex is null or m.ex=o.ex""")
def pub(k): d = store.get(f"src/chain/published/{k:02x}.jl.gz"); return [r[0] for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l) if "BTC" in r[2]] if d else []
with ThreadPoolExecutor(12) as ex: P = [x for R in ex.map(pub, range(256)) for x in R]
c.register("p_", pa.table({"a": P})); L = [w["a"] for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"] if w["c"] == "XBT"]; c.register("l_", pa.table({"a": L})); c.execute("delete from f where a in (select a from p_) or a in (select a from l_)")
n = c.execute("select count(*) from f").fetchone()[0]; assert n > 1_300_000; c.execute("create table s as select *, substr(sha1(a),1,2) k from f order by k, a"); print("to store", n, c.execute("select ex, count(*) from f group by 1 order by 2 desc").fetchall(), flush=True)
def one(k):
    R = c.cursor().execute("select a,ex,g,v,n,t0,t1 from s where k=? order by a", [f"{k:02x}"]).fetchall(); store.put(f"src/chain/named/btc/{k:02x}.jl.gz", gzip.compress(("\n".join(json.dumps(r) for r in R) + "\n").encode())); return len(R)
with ThreadPoolExecutor(6) as ex: print("stored", sum(ex.map(one, range(256))), flush=True)
lo, hi = c.execute("select min(t0), max(t1) from f").fetchone(); store.put("src/chain/named/btc/meta.json", json.dumps({"accounts": n, "from": lo, "to": hi, "test": {"accounts": J["test"][0], "found": J["test"][1], "wrong": J["test"][2], "against": "half of the addresses the exchanges publish, hidden from the method"}, "learned": J["learned"], "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
