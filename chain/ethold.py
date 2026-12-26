"""Ether itself (not the dollar coins, which we hold whole) paid to and from the accounts on sanctions lists and the accounts reported in public, since 2017, on Ethereum: who paid them, whom they paid, and which of them is an exchange, an exchange's
customer account or a listed party. Direct payments of 0.005 ether or more, from the public Amazon blockchain files; money a program pays out inside a transaction is not in this file. Prints counts only.
Usage: ethold.py year YYYY out.parquet [days]   |   ethold.py store DIR"""
import calendar, collections, csv, datetime as dt, glob, gzip, io, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store, duckdb, pyarrow as pa
from concurrent.futures import ThreadPoolExecutor
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; HX = re.compile(r"0x[0-9a-f]{40}$"); W = [dict(w, a=w["a"].lower()) for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"]]; LISTED = {w["a"]: w["b"] for w in W if HX.match(w["a"])}
L = set(LISTED) | {r["a"].lower() for r in (json.loads(l) for l in gzip.decompress(store.get("src/watchlists/crime_wallets.jl.gz")).decode().split("\n") if l) if HX.match(r["a"].lower())}; print("accounts looked for", len(L), flush=True); assert len(L) > 500
c = duckdb.connect(); c.execute("install httpfs; load httpfs; set memory_limit='11GB'; set temp_directory='/tmp/duck'; set http_retries=8; set http_timeout=120000; set threads=8")
if sys.argv[1] == "year":
    y, out = int(sys.argv[2]), sys.argv[3]; end = min(dt.date(y, 12, 31), dt.date.today() - dt.timedelta(2)); days = [dt.date(y, 1, 1) + dt.timedelta(i) for i in range((end - dt.date(y, 1, 1)).days + 1)][:int(sys.argv[4]) if len(sys.argv) > 4 else None]; s0 = time.time(); missing = []
    c.register("s_", pa.table({"a": sorted(L)})); c.execute("create table s as select * from s_"); c.execute("create table p (f varchar, t varchar, v double, d varchar)")
    def keys(d): return re.findall(r"<Key>([^<]*parquet)", subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/eth/transactions/date={d}/"], capture_output=True, text=True).stdout)
    with ThreadPoolExecutor(12) as ex: K = list(ex.map(keys, days))
    missing = [str(d) for d, k in zip(days, K) if not k]
    for i in range(0, len(days), 7):
        ks = [B + k for q in K[i:i + 7] for k in q]
        if not ks: continue
        for t in range(6):
            try: c.execute(f"insert into p select from_address, to_address, value/1e18, strftime(block_timestamp, '%Y-%m-%d') from read_parquet({ks}) where value>=5e15 and coalesce(receipt_status,1)=1 and to_address is not null and from_address<>to_address and (from_address in (select a from s) or to_address in (select a from s))"); break
            except Exception as e: print("again", str(e)[:100], flush=True); time.sleep(15 * (t + 1))
        else: raise SystemExit("could not read: nothing kept")
        if i % 56 == 0: print(days[i], "payments", c.execute("select count(*) from p").fetchone()[0], "seconds", round(time.time() - s0), flush=True)
    if len(missing) > 5: raise SystemExit(f"{len(missing)} days have no file")
    c.execute(f"copy (select a, way, o, sum(v) v, count(*) n, min(d) f, max(d) z from (select f a, 0 way, t o, v, d from p where f in (select a from s) union all select t, 1, f, v, d from p where t in (select a from s)) group by 1,2,3) to '{out}' (format parquet, compression zstd)")
    print(y, "missing", len(missing), "pairs", c.execute(f"select count(*) from read_parquet('{out}')").fetchone()[0], "seconds", round(time.time() - s0), flush=True); sys.exit()
F = sorted(glob.glob(sys.argv[2] + "/**/*.parquet", recursive=True)); print("years", len(F), flush=True)
if len(F) < 9: raise SystemExit("too few years: nothing written")
A = collections.defaultdict(lambda: ([], []))
for a, w, o, v, n, f, z in c.execute(f"select a, way, o, sum(v), sum(n), min(f), max(z) from read_parquet({F}) group by 1, 2, 3").fetchall(): A[a][w].append((o, v, int(n), f, z))
need = {x[0][2:] for S in A.values() for s in S for x in s}; TAG = {}; st = collections.Counter(); print("accounts", len(A), "others", len(need), flush=True)
def rows(k, what): d = store.get(f"src/chain/{what}/{k:02x}.jl.gz"); return [r for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l) if r[0].lower().removeprefix("0x") in need] if d else []
with ThreadPoolExecutor(8) as ex:
    for R in ex.map(lambda k: rows(k, "named/eth"), range(256)):
        for r in R: TAG["0x" + r[0].lower().removeprefix("0x")] = r[1]
    for R in ex.map(lambda k: rows(k, "published"), range(256)):
        for r in R: TAG["0x" + r[0].lower().removeprefix("0x")] = "=" + r[1]
for r in csv.DictReader(io.StringIO(store.get("src/chain/collecting_eth.csv").decode())): TAG[r["address"].lower()] = "=" + r["exchange"]
d = store.get("src/chain/collecting_eth_learned.json")
for a, x, _ in json.loads(d) if d else []: TAG["0x" + a.lower().removeprefix("0x")] = "=" + x
for a, b in LISTED.items(): TAG[a] = "!" + b
NUM = lambda v: float(f"{v:.8g}"); out = []
for a in sorted(A):
    S = [sorted(A[a][w], key=lambda x: -x[1]) for w in (1, 0)]; row = [a] + [[NUM(sum(x[1] for x in s)), sum(x[2] for x in s), len(s), min(x[3] for x in s), max(x[4] for x in s)] if s else None for s in S]; sv = False
    for s in S: sv |= any(TAG.get(x[0], "!")[0] != "!" for x in s); row.append([[x[0], NUM(x[1]), x[2], x[3], x[4], TAG.get(x[0], 0)] for x in [*[x for x in s if x[0] in TAG][:15], *[x for x in s if x[0] not in TAG][:10]]])
    out.append(json.dumps(row, separators=(",", ":"))); st["accounts"] += 1; st["with an exchange named"] += sv; st["sanctioned"] += a in LISTED; st["sanctioned, with an exchange named"] += sv and a in LISTED
print(dict(st), flush=True); store.put("src/chain/ethold/listed.jl.gz", gzip.compress(("\n".join(out) + "\n").encode())); store.put("src/chain/ethold/meta.json", json.dumps({"from": "2017-01-01", "to": max(x[4] for S in A.values() for s in S for x in s), **st, "built": time.strftime("%Y-%m-%d")}).encode())
