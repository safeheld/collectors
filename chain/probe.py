"""What the public Amazon blockchain files hold for more blockchains: folders, days, sizes and field names. Counts and field names only."""
import re, subprocess, duckdb, os
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"
def ls(p, delim=True, start=""):
    x = subprocess.run(["curl", "-s", "--retry", "4", f"{B}?list-type=2&prefix={p}" + ("&delimiter=/" if delim else "") + (f"&start-after={start}" if start else "")], capture_output=True, text=True).stdout
    return re.findall(r"<Prefix>([^<]+)</Prefix>", x)[1:], [(k, int(s), m[:10]) for k, m, s in re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>.*?<Size>(\d+)</Size>", x)]
print("top", ls("v1.1/")[0], ls("v1.1/sonarx/")[0], flush=True)
for r in ("sonarx/arbitrum/", "sonarx/base/", "sonarx/xrp/", "bnb/", "cronos/", "ton/"):
    P, K = ls("v1.1/" + r); print("\n==", r, [p.split("/")[-2] for p in P], len(K), flush=True)
    for p in P:
        if not re.search(r"token_transfer|transfer|transactions|logs|ledger|payment|jetton|messages", p): continue
        Q, K = ls(p)
        if len(Q) == 1: p = Q[0]; Q, K = ls(p)
        n = len(Q); last = Q[-1] if Q else p
        if n >= 990:   # more than one page of days: jump to this month
            for m in ("2026-12", "2026-11", "2026-10", "2026-06", "2025-12"):
                q = [k for k in ls(p, start=p + f"date={m}")[0]]
                if q: last = q[-1]; break
        F = ls(last, False)[1]; print(p, "folders", n, "first", Q[:1], "last", last, "files", len(F), "GB", round(sum(f[1] for f in F) / 1e9, 2), "written", F[:1] and F[0][2], flush=True)
        F = [f for f in F if f[0].endswith("parquet")]
        if F:
            k = min(F, key=lambda f: f[1])[0]; subprocess.run(["curl", "-sf", "-o", "/tmp/s.parquet", B + k]); 
            try: print("   fields", duckdb.sql("describe select * from read_parquet('/tmp/s.parquet')").fetchall().__repr__()[:1500], "rows", duckdb.sql("select count(*) from read_parquet('/tmp/s.parquet')").fetchone(), flush=True)
            except Exception as e: print("   unread", str(e)[:200], flush=True)
