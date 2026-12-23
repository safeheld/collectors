"""Field names and shapes of the public Amazon blockchain files for more blockchains. Counts, field names and coin totals only."""
import re, subprocess, duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"
c = duckdb.connect()
def keys(p): return re.findall(r"<Key>([^<]*parquet)</Key>", subprocess.run(["curl", "-s", "--retry", "4", f"{B}?list-type=2&prefix={p}"], capture_output=True, text=True).stdout)
D = "2026-12-10"
for r in ("sonarx/arbitrum/transfers", "sonarx/base/transfers", "sonarx/xrp/transfers", "ton/jetton_events", "bnb/transactions"):
    K = keys(f"v1.1/{r}/date={D}/"); print("\n==", r, len(K), flush=True)
    if not K: continue
    if "bnb" in r:
        print([x[:2] for x in c.sql(f"describe select * from read_parquet('{B}{K[0]}')").fetchall()], flush=True); continue
    fs = [f"/tmp/{i}.parquet" for i in range(len(K))]
    for k, f in zip(K, fs): subprocess.run(["curl", "-sf", "--retry", "4", "-o", f, B + k], check=True)
    print([x[:2] for x in c.sql(f"describe select * from read_parquet({fs})").fetchall()], "rows", c.sql(f"select count(*) from read_parquet({fs})").fetchall(), flush=True)
    cols = [x[0] for x in c.sql(f"describe select * from read_parquet({fs})").fetchall()]
    t = next((x for x in cols if x in ("token_address", "contract_address", "jetton_master", "currency", "token_symbol", "symbol")), None)
    if t: print("by", t, c.sql(f"select {t}, count(*) n from read_parquet({fs}) group by 1 order by 2 desc limit 14").fetchall(), flush=True)
    for x in ("type", "transfer_type", "token_symbol", "symbol", "issuer", "utime"):
        if x in cols and x != t: print("by", x, c.sql(f"select {x}, count(*) n from read_parquet({fs}) group by 1 order by 2 desc limit 8").fetchall(), flush=True)
