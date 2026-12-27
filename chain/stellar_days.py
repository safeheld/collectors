"""US-dollar (USDC, issued by Circle) payments between accounts on Stellar for a run of days, from the public Amazon blockchain files (one small file per ledger, about 17,000 a day),
added up by payer and payee. Same output as chain/hl_month.py. Read from the network's own transfer events, so payments made through contracts and exchanges between currencies count too.
Accounts are kept as 33 bytes: the 32-byte key, then the version byte (account or contract). Usage: stellar_days.py YYYY-MM-DD DAYS OUT-DIR"""
import base64, collections, datetime as dt, http.client, io, json, os, re, ssl, sys, threading, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import pyarrow as pa, pyarrow.parquet as pq
H = "aws-public-blockchain.s3.us-east-2.amazonaws.com"; USDC = "CCW67TSZV3SSS2HXMBQ5JFGCKJNXKZM7UQUWUZPUTHXSTZLEO7SJMI75"; L = threading.local(); LIM = int(os.environ.get("FILES") or 10**9)
def get(p):
    for t in range(9):
        try:
            c = getattr(L, "c", None)
            if c is None: c = L.c = http.client.HTTPSConnection(H, timeout=60, context=ssl.create_default_context())
            c.request("GET", p); r = c.getresponse(); b = r.read()
            if r.status == 200: return b
        except Exception: pass
        L.c = None; time.sleep(.5 * 2 ** t)
    raise SystemExit("not readable " + p[:120])
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8): c = (c << 1 ^ 0x1021) & 0xffff if c & 0x8000 else c << 1 & 0xffff
    return c
C = {}
def raw(a):   # G... or C... address to 33 bytes, checksum tested
    if a not in C: b = base64.b32decode(a); assert len(b) == 35 and crc(b[:33]) == b[33] | b[34] << 8, a; C[a] = b[1:33] + b[:1]   # key first, so accounts spread evenly over the stored files
    return C[a]
COL = ["closed_at", "transactions.list.element.operations.list.element.events", "transactions.list.element.successful"]
def one(k):
    b = get("/" + k.replace("=", "%3D")); out = []
    if USDC.encode() not in b and len(b) < 2000: return out
    f = pq.ParquetFile(io.BytesIO(b)); names = [f.schema.column(i).path for i in range(len(f.schema))]
    cols = [n for n in names if n == "closed_at" or ".operations." in n and ".events." in n and n.rsplit(".", 1)[1] in ("contract_id", "topics", "data")]
    for r in f.read(columns=cols).to_pylist():
        ts = int(r["closed_at"].timestamp())
        for t in r["transactions"]:
            for o in t["operations"]:
                for e in o["events"]:
                    if e["contract_id"] != USDC or '"transfer"' not in e["topics"][:24]: continue
                    T = json.loads(e["topics"]); a, z = T[1].get("address"), T[2].get("address"); d = json.loads(e["data"])
                    v = d.get("i128") or next((x["val"].get("i128") for x in d.get("map") or [] if x["key"].get("symbol") == "amount"), None)
                    if not a or not z or v is None or a == z or len(a) != 56 or len(z) != 56: continue   # muxed accounts carry the plain account in the topic; claimable balances and pools have other forms
                    v = int(v) / 1e7
                    if v >= 1: out.append((a, z, v, ts))
    return out
def keys(d):
    K, m = [], ""
    while True:
        t = get(f"/?list-type=2&prefix=v1.1/stellar/parquet/pubnet/v1/date%3D{d}/&max-keys=1000" + (f"&start-after={m}" if m else "")).decode(); k = re.findall(r"<Key>([^<]*)</Key>", t); K += k
        if "<IsTruncated>true" not in t: return K
        m = k[-1].replace("=", "%3D")
def batch(ks):
    P = collections.defaultdict(lambda: [0.0, 0, 9e18, 0])
    with ThreadPoolExecutor(24) as ex:
        for R in ex.map(one, ks):
            for a, z, v, ts in R: p = P[(a, z)]; p[0] += v; p[1] += 1; p[2] = min(p[2], ts); p[3] = max(p[3], ts)
    return dict(P)
if __name__ == "__main__":
    d0, n, out = dt.date.fromisoformat(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; os.makedirs(out, exist_ok=True)
    for i in range(n):
        d = d0 + dt.timedelta(i); s0 = time.time()
        if d >= dt.date.today(): break
        ks = keys(d)[:LIM]
        if not ks: print("stellar", d, "no files", flush=True); continue
        P = collections.defaultdict(lambda: [0.0, 0, 9e18, 0])
        with ProcessPoolExecutor(4, mp_context=__import__("multiprocessing").get_context("fork")) as ex:
            for R in ex.map(batch, [ks[j:j + 400] for j in range(0, len(ks), 400)]):
                for k, x in R.items(): p = P[k]; p[0] += x[0]; p[1] += x[1]; p[2] = min(p[2], x[2]); p[3] = max(p[3], x[3])
        I = list(P.items()); ts = lambda j: pa.array([x[1][j] * 1000 for x in I], pa.int64()).cast(pa.timestamp("ms")).cast(pa.timestamp("us"))
        pq.write_table(pa.table({"f": pa.array([raw(k[0]) for k, _ in I], pa.binary()), "t": pa.array([raw(k[1]) for k, _ in I], pa.binary()), "k": pa.array([2] * len(I), pa.int8()), "v": pa.array([x[0] for _, x in I], pa.float64()), "n": pa.array([x[1] for _, x in I], pa.int64()), "t0": ts(2), "t1": ts(3)}), f"{out}/stellar-{d}.parquet", compression="zstd")
        print("stellar", d, "ledgers", len(ks), "pairs", len(I), "payments", sum(x[1] for _, x in I), "dollars m", round(sum(x[0] for _, x in I) / 1e6, 1), "seconds", round(time.time() - s0), flush=True)
