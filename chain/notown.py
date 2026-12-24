"""A lending pool, a trading pool or a coin can look just like an exchange's collecting account: thousands of people pay into it. On 24 December 2026 six lending programs were found under Gate's name and a
bridge under Coinbase's. So every collecting account is asked on its own blockchain whether it is a program that gives itself a coin's name, and is compared with the list of known programs (programs.py)."""
import json, time, urllib.request, store
NODE = {"eth": "https://ethereum-rpc.publicnode.com", "arb": "https://arbitrum-one-rpc.publicnode.com", "base": "https://base-rpc.publicnode.com", "bnb": "https://bsc-rpc.publicnode.com"}; seen = {}
def ask(chain, m):
    for t in range(7):
        try: z = json.load(urllib.request.urlopen(urllib.request.Request(NODE[chain], json.dumps(m).encode(), {"content-type": "application/json", "user-agent": "curl/8.5.0"}), timeout=60)); return z if isinstance(z, list) else [z]
        except Exception as e: er = e; time.sleep(2 * (t + 1))
    raise SystemExit(f"{chain}: the node did not answer, so the collecting accounts could not be checked: {str(er)[:80]}")
def drop(chain, rows, at=0):
    """rows of (address as 20 bytes or as 40 letters, exchange, ...): the same rows without the programs"""
    if "known" not in seen: seen["known"] = json.loads(store.get("src/chain/programs.json") or b'{"programs":{}}')["programs"]
    tx = lambda a: (a if isinstance(a, str) else bytes(a).hex()).lower().replace("0x", ""); L = sorted({tx(r[at]) for r in rows} - {k[1] for k in seen if k[0] == chain})
    for i in range(0, len(L), 25):
        p = L[i:i + 25]; R = {}
        for z in ask(chain, [{"jsonrpc": "2.0", "id": j * 2 + k, "method": "eth_call", "params": [{"to": "0x" + a, "data": d}, "latest"]} for j, a in enumerate(p) for k, d in enumerate(("0x06fdde03", "0x95d89b41"))]): R[z.get("id")] = z.get("result") or "0x"
        for j, a in enumerate(p): seen[chain, a] = "0x" + a in seen["known"] or len(R.get(j * 2, "0x")) > 130 and len(R.get(j * 2 + 1, "0x")) > 130
    out = [r for r in rows if not seen[chain, tx(r[at])]]
    for r in rows:
        if seen[chain, tx(r[at])]: print("left out, a program and not an exchange's account:", chain, r[1], tx(r[at])[:12], flush=True)
    return out
