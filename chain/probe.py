"""Speed and coverage test of the SQD public portal (open archive of many blockchains): which datasets it has and how many token transfers a minute one machine reads. Prints counts only."""
import json, time, urllib.request, collections, datetime as dt
from concurrent.futures import ThreadPoolExecutor
P = "https://portal.sqd.dev/datasets"; UA = {"User-Agent": "Buckingham-Intelligence/1.0", "Content-Type": "application/json", "Accept-Encoding": "gzip"}
import gzip
def rq(u, d=None, t=120):
    r = urllib.request.urlopen(urllib.request.Request(u, data=json.dumps(d).encode() if d else None, headers=UA), timeout=t); b = r.read(); return r.status, (gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b), dict(r.headers)
try:
    s, b, h = rq(P); D = json.loads(b); print("datasets", len(D)); print(" ".join(x.get("dataset") or x.get("id") or str(x)[:40] for x in D))
except Exception as e: print("list", type(e).__name__, getattr(e, "code", ""), str(e)[:200])
T0 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
C = {"polygon-mainnet": ["0xc2132d05d31c914a87c6611c10748aeb04b58e8f", "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359", "0x2791bca1f2de4661ed88a30c99a7a9449aa84174"], "optimism-mainnet": ["0x94b008aa00579c1307b0ef2c499ad98a8ce58e58", "0x0b2c639c533813f4aa9d7837caf62653d097ff85", "0x7f5c764cbc14f9669b88837ca1490cca17c31607"],
     "avalanche-mainnet": ["0x9702230a8ea53601f5cd2dc00fdbc13d4df4a8c7", "0xb97ef9ef8734c71904d8002f8b6bc66dd9c48a6e"]}
for n, A in C.items():
    try:
        s, b, h = rq(f"{P}/{n}/metadata"); print(n, b[:300])
        s, b, h = rq(f"{P}/{n}/head"); H = json.loads(b); print(" head", H); top_ = H["number"] - 5000; at = top_ - 400000; t0 = time.time(); logs = size = calls = 0; cur = at
        while time.time() - t0 < 60 and cur < top_:
            q = {"type": "evm", "fromBlock": cur, "toBlock": top_, "fields": {"block": {"number": True, "timestamp": True}, "log": {"address": True, "topics": True, "data": True}}, "logs": [{"address": A, "topic0": [T0]}]}
            try: s, b, h = rq(f"{P}/{n}/stream", q)
            except Exception as e: print("  err", getattr(e, "code", ""), (e.read()[:200] if hasattr(e, "read") else str(e)[:100])); time.sleep(3); continue
            calls += 1; size += len(b); L = b.decode().strip().split("\n"); logs += sum(len(json.loads(x).get("logs") or []) for x in L); cur = json.loads(L[-1])["header"]["number"] + 1
        print(" blocks", cur - at, "logs", logs, "MB", size >> 20, "calls", calls, "sec", round(time.time() - t0), {k: v for k, v in h.items() if "rate" in k.lower() or "limit" in k.lower()}, flush=True)
    except Exception as e: print(n, type(e).__name__, getattr(e, "code", ""), str(e)[:200], flush=True)
