"""One month of the years before the whole Bitcoin record we hold (it starts in January 2023), read only for the accounts on sanctions lists and the ransomware accounts reported in public: who paid them and whom they paid. From the public Amazon
blockchain files. Prints counts only.   Usage: btcold_month.py YYYY-MM out.parquet"""
import calendar, collections, datetime as dt, gzip, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store, duckdb, pyarrow as pa, pyarrow.parquet as pq
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; ym, out = sys.argv[1:3]; y, m = map(int, ym.split("-")); s0 = time.time()
L = {w["a"] for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"] if w["c"] == "XBT"}
L |= {r["a"] for r in (json.loads(l) for l in gzip.decompress(store.get("src/watchlists/crime_wallets.jl.gz")).decode().split("\n") if l) if re.match(r"(bc1|[13])[A-Za-z0-9]{20,}$", r["a"])}
if os.environ.get("NEXT"): L = set(json.loads(store.get("src/chain/btcold/next.json")))   # the accounts in between (chain/btcold_next.py)
print("accounts looked for", len(L), flush=True); assert len(L) > (100 if os.environ.get("NEXT") else 8000)
c = duckdb.connect(); c.execute("set memory_limit='11GB'; set temp_directory='/tmp/duck'"); c.register("s_", pa.table({"a": list(L)})); c.execute("create table s as select * from s_"); R = collections.defaultdict(lambda: [0.0, 0, None, None]); kept = 0; missing = []; seen = set()
for i in range(calendar.monthrange(y, m)[1]):
    d = dt.date(y, m, 1) + dt.timedelta(i); x = subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/btc/transactions/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x); raw = []
    if not ks: missing.append(str(d)); continue
    for j, k in enumerate(ks): r = f"/tmp/raw_{j}.parquet"; subprocess.run(["curl", "-sf", "--retry", "5", "-o", r, B + k], check=True); raw.append(r)
    c.execute(f"create or replace table t as select hash h, list_transform(inputs, lambda x: x.address) ia, list_transform(inputs, lambda x: x.value) iv, list_transform(outputs, lambda x: x.address) oa, list_transform(outputs, lambda x: x.value) ov from read_parquet({raw}) where not is_coinbase")
    for h, ia, iv, oa, ov in c.execute("select * from t where h in (select h from (select h, unnest(ia) a from t union all select h, unnest(oa) from t) where a in (select a from s))").fetchall():
        if h in seen: continue
        seen.add(h); kept += 1; I = collections.Counter(); O = collections.Counter(); day = str(d)
        for a, v in zip(ia, iv): I[a] += v or 0
        for a, v in zip(oa, ov): O[a] += v or 0
        tot = sum(I.values()) or 1; main = max(I, key=I.get) if I else None
        def add(a, way, o, v):
            q = R[(a, way, o)]; q[0] += v; q[1] += 1; q[2] = min(q[2] or day, day); q[3] = max(q[3] or day, day)
        for a in set(I) & L:   # it paid: its share of every payment that did not come back to the payers
            for o, v in O.items():
                if o and o not in I: add(a, 0, o, v * I[a] / tot)
        for a in set(O) & L:   # it was paid: by the largest payer of that payment
            if a not in I and main: add(a, 1, main, O[a])
    for r in raw: os.remove(r)
K = list(R); pq.write_table(pa.table({"a": [k[0] for k in K], "way": [k[1] for k in K], "o": [k[2] for k in K], "v": [R[k][0] for k in K], "n": [R[k][1] for k in K], "f": [R[k][2] for k in K], "z": [R[k][3] for k in K]}, schema=pa.schema([("a", pa.string()), ("way", pa.int8()), ("o", pa.string()), ("v", pa.float64()), ("n", pa.int32()), ("f", pa.string()), ("z", pa.string())])), out)
print(ym, "missing", len(missing), "payments kept", kept, "pairs", len(K), "seconds", round(time.time() - s0), flush=True)
