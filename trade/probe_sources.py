"""Which open sources give Tron USDT transfers in bulk, and how large the free public files for other blockchains are. Prints counts, sizes and timings only."""
import json, subprocess, time, re
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
def post(u, body, t=60):
    s = time.time(); r = subprocess.run(["curl", "-sS", "--compressed", "--max-time", str(t), "-A", UA, "-H", "content-type: application/json", "-d", json.dumps(body), "-w", "\n%{http_code}", u], capture_output=True).stdout.decode("utf8", "replace")
    b, _, c = r.rpartition("\n"); 
    try: j = json.loads(b)
    except ValueError: j = {"raw": b[:200]}
    return c, j, round(time.time() - s, 1), len(b)
USDT = "0xa614f803b6fd780986a42c78ec9c7f77e6ded13c"; TR = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
for u in ("https://api.trongrid.io/jsonrpc", "https://tron-rpc.publicnode.com/jsonrpc", "https://tron.drpc.org"):
    c, j, s, n = post(u, {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []}); print("P", u, c, s, str(j)[:160])
    try: h = int(j["result"], 16)
    except Exception: continue
    for back, span in ((1000, 1), (1000, 20), (1000, 100), (1000, 500), (20_000_000, 100), (50_000_000, 100)):
        c, j, s, n = post(u, {"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs", "params": [{"address": USDT, "fromBlock": hex(h - back), "toBlock": hex(h - back + span - 1), "topics": [TR]}]})
        r = j.get("result"); print("P  back", back, "span", span, "http", c, "logs", len(r) if isinstance(r, list) else str(j)[:200], "s", s, "bytes", n); time.sleep(1.5)
S = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"
for p in ("v1.0/eth/token_transfers/date=2026-12-10/", "v1.0/btc/transactions/date=2026-12-10/", "v1.1/sonarx/arbitrum/transfers/date=2026-12-10/", "v1.1/sonarx/base/transfers/date=2026-12-10/", "v1.1/sonarx/xrp/transfers/date=2026-12-10/", "v1.1/bnb/transactions/date=2026-12-10/"):
    s = time.time(); x = subprocess.run(["curl", "-s", S + "?list-type=2&prefix=" + p], capture_output=True, text=True).stdout; z = [int(v) for v in re.findall(r"<Size>(\d+)", x)]; ks = re.findall(r"<Key>([^<]+)", x)
    print("P s3", p, len(z), "files", round(sum(z) / 1e9, 2), "GB")
    if ks and z:
        s = time.time(); subprocess.run(["curl", "-s", "-o", "/tmp/x.bin", S + ks[-1]]); print("P    one file", round(z[-1] / 1e6), "MB in", round(time.time() - s, 1), "s")
