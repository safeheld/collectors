"""Accounts frozen by the issuers of USDT and USDC on Ethereum, as the issuers themselves recorded it on the blockchain: frozen, released, or the coins destroyed. From the public Amazon blockchain files.
Usage: frozen_eth.py FIRST-DAY LAST-DAY out.jsonl"""
import datetime as dt, json, re, subprocess, sys, time
import duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; a, z = map(dt.date.fromisoformat, sys.argv[1:3]); out = open(sys.argv[3], "w")
USDT, USDC = "0xdac17f958d2ee523a2206206994597c13d831ec7", "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
EV = {"0x42e160154868087d6bfdc0ca23d96a1c1cfa32f1b72ba9ba27b69b98a0d819dc": "frozen", "0xd7e9ec6e6ecd65492dce6bf513cd6867560d49544421d0783ddf06e76c24470c": "released", "0x61e6e66b0d6339b2980aecc6ccc0039736791f0ccde9ed512e789a7fbdd698c6": "destroyed",
      "0xffa4e6181777692565cf28528fc88fd1516ea86b56da075235fa575af6a4b855": "frozen", "0x117e3210bb9aa7d9baff172026820255c6f6c30ba8999d1c2fd88e2848137c4e": "released"}
c = duckdb.connect(); c.execute("set threads=8"); n = 0; s0 = time.time(); missing = []; d = a
while d <= z:
    x = subprocess.run(["curl", "-s", "--retry", "5", f"{B}?list-type=2&prefix=v1.0/eth/logs/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x)
    if not ks: missing.append(str(d)); d += dt.timedelta(1); continue
    for go in range(5):
        try:
            R = c.execute(f"select lower(address), topics, data, block_timestamp, transaction_hash from read_parquet({[B + k for k in ks]}) where lower(address) in ('{USDT}','{USDC}') and topics[1] in ({','.join(repr(e) for e in EV)})").fetchall(); break
        except duckdb.Error as e: print("again", d, str(e)[:90], flush=True); time.sleep(8 * (go + 1))
    else: missing.append(str(d)); R = []
    for ad, tp, data, ts, tx in R:
        data = (data or "0x")[2:]; who = "0x" + (tp[1][-40:] if len(tp) > 1 else data[24:64]); amt = int(data[64:128], 16) / 1e6 if EV[tp[0]] == "destroyed" and len(data) >= 128 else None
        out.write(json.dumps([who.lower(), "USDT" if ad == USDT else "USDC", EV[tp[0]], str(ts)[:19], amt, tx]) + "\n"); n += 1
    d += dt.timedelta(1)
out.close(); print(a, z, "events", n, "missing", len(missing), missing[:5], "seconds", round(time.time() - s0), flush=True)
