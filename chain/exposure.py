"""Accounts that have paid, or been paid by, an account printed on a US sanctions list: directly, or through one private account in between.
The one in between must be a private account: money that passes through an exchange or any account with many counterparties is mixed and proves nothing.
Called by the naming scripts, which have already loaded the payments (table e), collecting accounts (s) and named accounts (named)."""
import gzip, json, time
from concurrent.futures import ThreadPoolExecutor
def run(c, store, chain, to_raw, to_text):
    W = json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"]; L = {}
    for w in W:
        try: L.setdefault(to_raw(w["a"]), w)
        except Exception: pass
    for l in gzip.decompress(store.get("src/watchlists/official_wallets.jl.gz") or gzip.compress(b"")).decode().split("\n"):   # accounts the FBI or a US court claim names for stolen coins (official.py)
        w = json.loads(l) if l else {}
        if w.get("t") == "theft":
            try: L.setdefault(to_raw(w["a"]), w)
            except Exception: pass
    c.execute("create table l(a blob)"); c.executemany("insert into l values (?)", [(a,) for a in L])
    print("listed accounts on", chain, len(L), "seen paying or paid in the period", c.execute("select count(*) from l where a in (select f from e union select t from e)").fetchone()[0], flush=True)
    # d = 'in': money came from the listed account; 'out': money went to it
    c.execute("""create table x1 as select t a,'in' d,f lst,cast(null as blob) via,sum(v) v,sum(n) n,min(t0) t0,max(t1) t1 from e where f in (select a from l) and t not in (select a from l) group by 1,2,3
                 union all select f,'out',t,null,sum(v),sum(n),min(t0),max(t1) from e where t in (select a from l) and f not in (select a from l) group by 1,2,3""")
    c.execute("""create table deg as select a, count(distinct o) k from (select f a, t o from e where f in (select a from x1) union all select t, f from e where t in (select a from x1)) group by 1""")
    c.execute("create table mid as select distinct a from x1 where a not in (select a from s) and a in (select a from deg where k<=60)")
    c.execute("create table em as select f,t,sum(v) v,sum(n) n,min(t0) t0,max(t1) t1 from e where f in (select a from mid) or t in (select a from mid) group by 1,2")
    c.execute("""create table x2 as select e.t a,'in' d,x.lst,x.a via,least(sum(e.v),max(x.v)) v,sum(e.n) n,min(e.t0) t0,max(e.t1) t1 from em e join x1 x on e.f=x.a and x.d='in' where x.a in (select a from mid) and e.t not in (select a from l) and e.t1>=x.t0 group by 1,2,3,4
                 union all select e.f,'out',x.lst,x.a,least(sum(e.v),max(x.v)),sum(e.n),min(e.t0),max(e.t1) from em e join x1 x on e.t=x.a and x.d='out' where x.a in (select a from mid) and e.f not in (select a from l) and e.t0<=x.t1 group by 1,2,3,4""")
    print("direct dealings", c.execute("select d,count(distinct a),sum(v) from x1 group by 1").fetchall(), "one account in between", c.execute("select d,count(distinct a),sum(v) from x2 group by 1").fetchall(), flush=True)
    c.execute("""create table xx as select * from (select *, row_number() over (partition by a order by hop, v desc) r from (select 1 hop,* from x1 union all select 2,* from x2 where v>=100)) where r<=25""")
    # where listed accounts sent money: the services their payments reached
    print("services reached by listed accounts", c.execute("select coalesce(n.ex,s.ex) ex,count(distinct x.a),round(sum(x.v)) from x1 x left join named n using(a) left join s using(a) where x.d='in' and coalesce(n.ex,s.ex) is not null group by 1 order by 3 desc").fetchall(), flush=True)
    def out(k):
        R = c.cursor().execute("select a,hop,d,lst,via,round(v),n,strftime(t0,'%Y-%m-%d'),strftime(t1,'%Y-%m-%d') from xx where substr(lower(hex(a)),1,2)=? order by a,r", [f"{k:02x}"]).fetchall()
        T = [json.dumps([to_text(r[0]), r[1], r[2], to_text(r[3]), to_text(r[4]) if r[4] else None, *r[5:]]) for r in R]
        store.put(f"src/chain/exposure/{chain}/{k:02x}.jl.gz", gzip.compress(("\n".join(T) + "\n").encode())); return len(T)
    with ThreadPoolExecutor(4) as ex: n = sum(ex.map(out, range(256)))
    lo, hi = c.execute("select strftime(min(t0),'%Y-%m-%d'),strftime(max(t1),'%Y-%m-%d') from e").fetchone()
    store.put(f"src/chain/exposure/{chain}/meta.json", json.dumps({"rows": n, "listed": len(L), "from": lo, "to": hi, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()); print("exposure rows stored", n, flush=True)
