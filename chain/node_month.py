"""US-dollar coin payments (USDT and USDC, checked on the blockchain itself by name, decimals and supply) on one more Ethereum-type blockchain, read from that blockchain's own free public
node at a gentle speed, newest month first, added up by payer, payee and coin. Same output as chain/eth_month.py, one file a month, so a run that stops can go on later.
Usage: node_month.py CHAIN OUTDIR FROM-MONTH [TO-MONTH]      (chains, nodes and coins are in chain/nodes.json)"""
import calendar, collections, datetime as dt, gzip, json, os, random, re, sys, threading, time, urllib.error, urllib.request
import numpy as np, pyarrow as pa, duckdb
from concurrent.futures import ThreadPoolExecutor
try: import orjson; loads = orjson.loads
except ImportError: loads = json.loads
ch, out, first = sys.argv[1:4]; last = sys.argv[4] if len(sys.argv) > 4 else time.strftime("%Y-%m"); K = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nodes.json")))[ch]; URL, COIN = K["node"], K["coins"]
GAP = 1 / float(os.environ.get("RPS") or 4); LIMIT = float(os.environ.get("HOURS") or 5.2) * 3600; T0 = time.time(); os.makedirs(out, exist_ok=True); st = collections.Counter(); lock = threading.Lock(); nxt = [0.0]
TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
class TooBig(Exception): pass
def rpc(m, p, tries=9):
    for t in range(tries):
        with lock: w = nxt[0] = max(nxt[0] + GAP, time.time())
        time.sleep(max(0, w - time.time())); st["calls"] += 1
        try:
            r = urllib.request.urlopen(urllib.request.Request(URL, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), headers={"Content-Type": "application/json", "Accept-Encoding": "gzip", "User-Agent": "Buckingham-Intelligence/1.0"}), timeout=60)
            b = r.read(); st["bytes"] += len(b); d = loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            b = e.read()[:300].decode("utf8", "ignore"); st[f"http_{e.code}"] += 1
            if e.code in (400, 413, 422) or e.code != 429 and re.search(r"range|limit exceeded|too (?:large|many)|max results|response size", b, re.I) and m == "eth_getLogs": raise TooBig(b)
            time.sleep(min(90, 2 ** t + random.random())); continue
        except (OSError, ValueError) as e:
            st["no_answer"] += 1
            if m == "eth_getLogs" and t >= 2: raise TooBig(str(e)[:80])
            time.sleep(min(60, 2 ** t)); continue
        if d.get("error"):
            e = str(d["error"])
            if re.search(r"rate|too many requests|capacity|compute units|throttl", e, re.I) and not re.search(r"block range|range is too", e, re.I): st["asked_to_slow_down"] += 1; time.sleep(min(90, 3 * 2 ** t)); continue
            if m == "eth_getLogs" and re.search(r"range|limit|exceed|too (?:large|many|big)|max|timeout|timed out|size|results", e, re.I): raise TooBig(e[:200])
            st["error"] += 1; err = e
            if t >= 3: raise RuntimeError(f"{m}: {e[:200]}")
            time.sleep(2 ** t); continue
        return d.get("result")
    raise RuntimeError(f"{m}: no answer after {tries} tries")
TS = {}
def ts(b):
    if b not in TS:
        r = rpc("eth_getBlockByNumber", [hex(b), False])
        if not r: raise RuntimeError(f"block {b} not held")
        TS[b] = int(r["timestamp"], 16)
    return TS[b]
HEAD = int(rpc("eth_blockNumber", []), 16) - 40
def block_at(t):   # the first block at or after a moment
    lo, hi = 1, HEAD
    if ts(hi) <= t: return hi + 1
    try:
        if ts(lo) >= t: return lo
    except RuntimeError: pass
    a, b = lo, hi; ta, tb = TS.get(lo, 1438269973), ts(hi)
    for i in range(60):
        if b - a <= 1: break
        g = a + int((b - a) * (t - ta) / max(1, tb - ta)) if i % 3 < 2 else (a + b) // 2; g = min(b - 1, max(a + 1, g)); x = ts(g)
        if x >= t: b, tb = g, x
        else: a, ta = g, x
    return b
def anchors(lo, hi):   # block to time by straight lines, cut finer until each line is right to two minutes
    P = [(lo, ts(lo)), (hi, ts(hi))]; Q = [(P[0], P[1])]
    while Q:
        (a, ta), (b, tb) = Q.pop()
        if b - a < 50: continue
        m = (a + b) // 2; x = ts(m); P.append((m, x))
        if abs(x - (ta + tb) / 2) > 120: Q += [((a, ta), (m, x)), ((m, x), (b, tb))]
    P.sort(); return np.array([p[0] for p in P], float), np.array([p[1] for p in P], float)
WIN = [int(os.environ.get("WIN") or 1000)]; CAP = [20000]; calls = {}
def logs(a, b):   # every dollar-coin payment in blocks a..b, split when the node says it is too much
    try: r = rpc("eth_getLogs", [{"fromBlock": hex(a), "toBlock": hex(b), "address": list(COIN), "topics": [TOPIC]}])
    except TooBig as e:
        if a == b: raise RuntimeError(f"one block is too big: {e}")
        n = b - a + 1; m = re.search(r"(?:maximum|max|limit|up to|over|exceeds?)\D{0,60}?(\d{2,6})(?: blocks| block)?", str(e)); k = int(m[1]) if m and "result" not in str(e) and 10 <= int(m[1]) < n else n // 2
        with lock: CAP[0] = min(CAP[0], max(1, k)) if "range" in str(e) or n <= 200 else CAP[0]; WIN[0] = max(1, min(WIN[0], k)); st["splits"] += 1
        return [x for s in range(a, b + 1, max(1, k)) for x in logs(s, min(b, s + max(1, k) - 1))]
    return r or []
def rows(L):
    f, t, k, v, bn, tm = [], [], [], [], [], []
    for x in L:
        T = x["topics"]
        if len(T) != 3 or x.get("removed"): continue
        c = COIN.get(x["address"].lower()); q = int(x["data"][:66], 16) / 10 ** c[1] if c and len(x["data"]) > 2 else 0
        if q < 1: continue
        f.append(bytes.fromhex(T[1][-40:])); t.append(bytes.fromhex(T[2][-40:])); k.append(c[0]); v.append(q); bn.append(int(x["blockNumber"], 16)); s = x.get("blockTimestamp"); tm.append(int(s, 16) if isinstance(s, str) and s.startswith("0x") else 0)
    return f, t, k, v, bn, tm
def month(ym):
    y, m = map(int, ym.split("-")); a = calendar.timegm((y, m, 1, 0, 0, 0)); e = calendar.timegm((y + m // 12, m % 12 + 1, 1, 0, 0, 0)); s0 = time.time(); e = min(e, int(dt.datetime.combine(dt.datetime.now(dt.timezone.utc).date(), dt.time(), dt.timezone.utc).timestamp()))
    lo, hi = block_at(a), block_at(e) - 1
    if hi < lo: return None
    X, Y = anchors(lo, hi); con = duckdb.connect(); con.execute("set memory_limit='6GB'; create table m(f blob,t blob,k tinyint,v double,n bigint,t0 bigint,t1 bigint)"); buf = [[] for _ in range(6)]; n = 0
    def flush():
        if not buf[0]: return
        bn = np.array(buf[4], float); tm = np.array(buf[5], np.int64); tm = np.where(tm > 0, tm, np.interp(bn, X, Y).astype(np.int64))
        con.register("x", pa.table({"f": pa.array(buf[0], pa.binary()), "t": pa.array(buf[1], pa.binary()), "k": pa.array(buf[2], pa.int8()), "v": pa.array(buf[3], pa.float64()), "s": pa.array(tm)})); con.execute("insert into m select f,t,k,sum(v),count(*),min(s),max(s) from x group by 1,2,3"); con.unregister("x")
        for b in buf: b.clear()
    at = lo; TH = int(os.environ.get("THREADS") or 3)
    with ThreadPoolExecutor(TH) as ex:
        while at <= hi:
            J = []; w0 = WIN[0]
            for _ in range(TH * 2):
                if at > hi: break
                b = min(hi, at + WIN[0] - 1); J.append((at, b, ex.submit(lambda p: rows(logs(*p)), (at, b)))); at = b + 1
            big = 0
            for p, q, j in J:
                r = j.result(); n += len(r[0]); big = max(big, len(r[0]))
                for b, z in zip(buf, r): b.extend(z)
            if WIN[0] == w0 and big < 4000 and WIN[0] < CAP[0]: WIN[0] = min(CAP[0], WIN[0] * 2)
            elif big > 15000: WIN[0] = max(1, WIN[0] // 2)
            if len(buf[0]) > 1500000: flush()
            if time.time() - T0 > LIMIT: print(ch, ym, "stopped by the clock at", round(100 * (at - lo) / (hi - lo + 1)), "%", dict(st), flush=True); return "stop"
    flush(); p = f"{out}/{ch}-{ym}.parquet"
    con.execute(f"copy (select f,t,k,sum(v) v,sum(n)::bigint n,to_timestamp(min(t0))::timestamp t0,to_timestamp(max(t1))::timestamp t1 from m group by 1,2,3) to '{p}' (format parquet, compression zstd)")
    r = con.execute(f"select count(*), coalesce(sum(n),0), coalesce(sum(v),0) from read_parquet('{p}')").fetchone(); con.close()
    print(ch, ym, "blocks", hi - lo + 1, "window", WIN[0], "pairs", r[0], "payments", int(r[1]), "dollars m", round(r[2] / 1e6, 1), "file MB", round(os.path.getsize(p) / 1e6, 2), "seconds", round(time.time() - s0), "calls", st["calls"], {k: v for k, v in st.items() if k not in ("calls", "bytes")}, flush=True)
    return r[1]
if __name__ == "__main__":
    y, m = map(int, last.split("-")); empty = 0
    while f"{y}-{m:02d}" >= first:
        ym = f"{y}-{m:02d}"
        if not os.path.exists(f"{out}/{ch}-{ym}.parquet"):
            try: r = month(ym)
            except RuntimeError as e: print(ch, ym, "failed:", str(e)[:200], dict(st), flush=True); r = None
            if r == "stop": break
            empty = empty + 1 if not r else 0
            if empty >= 3: print(ch, "nothing before", ym, flush=True); break
        m -= 1
        if m == 0: y, m = y - 1, 12
    print(ch, "done", round(time.time() - T0), "seconds", dict(st), flush=True)
