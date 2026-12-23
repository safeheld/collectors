"""Accounts frozen by Tether on Tron, as Tether itself recorded it on the blockchain, from the public TronGrid service at a gentle steady rate. Usage: frozen_tron.py out.jsonl"""
import http.client, json, ssl, sys, time, datetime as dt, hashlib
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"; USDT = "0xa614f803b6fd780986a42c78ec9c7f77e6ded13c"
EV = {"0x42e160154868087d6bfdc0ca23d96a1c1cfa32f1b72ba9ba27b69b98a0d819dc": "frozen", "0xd7e9ec6e6ecd65492dce6bf513cd6867560d49544421d0783ddf06e76c24470c": "released", "0x61e6e66b0d6339b2980aecc6ccc0039736791f0ccde9ed512e789a7fbdd698c6": "destroyed"}
gap, last, C = 0.9, 0.0, None
def rpc(m, p):
    global gap, last, C
    for a in range(12):
        time.sleep(max(0, last + gap - time.time())); last = time.time()
        try:
            C = C or http.client.HTTPSConnection("api.trongrid.io", timeout=90, context=ssl.create_default_context()); C.request("POST", "/jsonrpc", json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}), {"content-type": "application/json", "user-agent": UA}); r = C.getresponse(); b = r.read()
            if r.status == 200:
                j = json.loads(b)
                if "result" in j: return j["result"]
                return {"error": j.get("error")}
            if r.status in (403, 429): gap = min(6, gap * 1.5); time.sleep(20 * (a + 1)); print("asked to slow down", flush=True)
        except (OSError, ValueError, http.client.HTTPException): C = None; time.sleep(3 * (a + 1))
    raise SystemExit("the service stopped answering")
AL = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def taddr(h):
    p = bytes.fromhex("41" + h); n = int.from_bytes(p + hashlib.sha256(hashlib.sha256(p).digest()).digest()[:4], "big"); s = ""
    while n: n, r = divmod(n, 58); s = AL[r] + s
    return s
head = int(rpc("eth_blockNumber", []), 16); t = int(rpc("eth_getBlockByNumber", [hex(head), False])["timestamp"], 16); out = open(sys.argv[1], "w"); n = 0; step = 5000; b = int(sys.argv[2]) if len(sys.argv) > 2 else 8_418_000; calls = 0; s0 = time.time(); when = {}   # the coin was issued on Tron in April 2019
stop = int(sys.argv[3]) if len(sys.argv) > 3 else head; head = min(head, stop)
while b <= head:
    e = min(head, b + step - 1); R = rpc("eth_getLogs", [{"address": USDT, "fromBlock": hex(b), "toBlock": hex(e), "topics": [list(EV)]}]); calls += 1
    if isinstance(R, dict):
        if calls < 5 or step <= 50: print("answer", str(R)[:200], flush=True)
        if step <= 50: raise SystemExit("refused")
        step //= 2; continue
    for x in R:
        d = (x.get("data") or "0x")[2:]; k = EV[x["topics"][0]]; who = x["topics"][1][-40:] if len(x["topics"]) > 1 else d[24:64]; bn = int(x["blockNumber"], 16)
        if b not in when: when[b] = (bn, int(rpc("eth_getBlockByNumber", [hex(bn), False])["timestamp"], 16))   # one real clock reading per stretch; blocks come every 3 seconds
        at = when[b][1] + 3 * (bn - when[b][0])
        out.write(json.dumps([taddr(who), "USDT", k, dt.datetime.fromtimestamp(at, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), int(d[-64:], 16) / 1e6 if k == "destroyed" and d else None, x.get("transactionHash")]) + "\n"); n += 1
    if calls % 500 == 0: print("at", e, "of", head, "events", n, "calls", calls, "s", round(time.time() - s0), flush=True); out.flush()
    b = e + 1
print("events", n, "calls", calls, "seconds", round(time.time() - s0), flush=True)
