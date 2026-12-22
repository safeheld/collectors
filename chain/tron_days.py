"""USDT payments on Tron, added up by payer and payee for each day, read block by block from the public TronGrid service at a gentle steady rate.
Usage: tron_days.py FIRST-DAY DAYS OUTDIR"""
import datetime as dt, json, os, subprocess, sys, time
import duckdb, pyarrow as pa, pyarrow.parquet as pq
U = "https://api.trongrid.io/jsonrpc"; UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
USDT, TR = "0xa614f803b6fd780986a42c78ec9c7f77e6ded13c", "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
import http.client, ssl, gzip
gap, lastcall, C = 0.9, 0.0, None
def rpc(m, p):
    global gap, lastcall, C
    for a in range(12):
        time.sleep(max(0, lastcall + gap - time.time())); lastcall = time.time()
        try:
            C = C or http.client.HTTPSConnection("api.trongrid.io", timeout=90, context=ssl.create_default_context())
            C.request("POST", "/jsonrpc", json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}), {"content-type": "application/json", "user-agent": UA, "accept-encoding": "gzip"}); r = C.getresponse(); b = r.read()
            if r.getheader("content-encoding") == "gzip": b = gzip.decompress(b)
            if r.status == 200:
                j = json.loads(b)
                if "result" in j: return j["result"]
                if (j.get("error") or {}).get("code") == -32005: return None      # more than 10,000 payments: read a shorter stretch
            if r.status in (403, 429): gap = min(6, gap * 1.5); time.sleep(20 * (a + 1)); print("asked to slow down, gap now", round(gap, 1), flush=True)
        except (OSError, ValueError, http.client.HTTPException): C = None; time.sleep(3 * (a + 1))
    raise SystemExit("the service stopped answering")
tm = lambda n: int(rpc("eth_getBlockByNumber", [hex(n), False])["timestamp"], 16)
head = int(rpc("eth_blockNumber", []), 16); t_head = tm(head)
def block_at(ts):   # first block at or after a moment (blocks come every 3 seconds, with a few gaps)
    n = head - (t_head - ts) // 3
    for _ in range(12):
        d = ts - tm(n)
        if abs(d) <= 3: break
        n += d // 3 if abs(d) > 3 else 0
    while tm(n) < ts: n += 1
    while tm(n - 1) >= ts: n -= 1
    return n
d0, days, out = dt.date.fromisoformat(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; os.makedirs(out, exist_ok=True); calls = 0
for i in range(days):
    d = d0 + dt.timedelta(i); ts = int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp())
    if ts + 86400 > t_head: break
    s = time.time(); a, z = block_at(ts), block_at(ts + 86400); n, step = a, 120; F, T, V, B = [], [], [], []
    while n < z:
        e = min(z - 1, n + step - 1); L = rpc("eth_getLogs", [{"address": USDT, "fromBlock": hex(n), "toBlock": hex(e), "topics": [TR]}]); calls += 1
        if L is None: step = max(5, step // 2); continue
        for x in L:
            v = int(x["data"], 16) if x.get("data") not in (None, "", "0x") else 0
            if v >= 1_000_000 and len(x["topics"]) > 2: F.append(bytes.fromhex(x["topics"][1][-40:])); T.append(bytes.fromhex(x["topics"][2][-40:])); V.append(v / 1e6); B.append(ts + int((int(x["blockNumber"], 16) - a) * 86400 / (z - a)))
        n = e + 1
        if len(L) < 6000: step = min(250, int(step * 1.15) + 1)
        elif len(L) > 8800: step = int(step * 0.85)
    tab = pa.table({"f": pa.array(F, pa.binary()), "t": pa.array(T, pa.binary()), "v": V, "ts": B}); c = duckdb.connect(); c.register("x", tab)
    c.execute(f"copy (select f,t,sum(v) v,count(*) n,to_timestamp(min(ts))::timestamp t0,to_timestamp(max(ts))::timestamp t1 from x group by 1,2) to '{out}/{d}.parquet' (format parquet, compression zstd)")
    print(d, "blocks", z - a, "payments", len(V), "dollars bn", round(sum(V) / 1e9, 1), "MB", round(os.path.getsize(f"{out}/{d}.parquet") / 1e6), "calls", calls, "s", round(time.time() - s), flush=True)
