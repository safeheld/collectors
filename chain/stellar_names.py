"""Names on Stellar from the network's public directory, kept by StellarExpert and open to correction by anyone (github.com/stellar-expert/public-directory, MIT licence): the exchanges, custodians and issuers
behind well-known accounts, and the accounts reported there as fraud. Writes src/chain/directory_stellar.json for the live service and the payment files. Prints counts only."""
import collections, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
U = "https://api.stellar.expert/explorer/directory?limit=200&order=asc&sort=address"; A, c = [], ""
while True:
    for t in range(8):
        try: d = json.load(urllib.request.urlopen(urllib.request.Request(U + (f"&cursor={c}" if c else ""), headers={"User-Agent": "Buckingham-Intelligence/1.0"}), timeout=60)); break
        except Exception as e:
            if t == 7: raise
            time.sleep(5 * (t + 1))
    R = d["_embedded"]["records"]
    if not R: break
    A += R; c = R[-1]["address"]; time.sleep(.5)
KEY = {"cryptocom": "crypto-com", "crypto.com": "crypto-com", "gateio": "gate", "gate.io": "gate", "okex": "okx", "huobi": "htx", "cex.io": "cex-io", "poloniex exchange": "poloniex"}
def service(n): k = re.sub(r"\s+", " ", re.sub(r"(?i)\b(?:deposits?|withdrawals?|cold ?storage|cold|hot|wallet|account|legacy|exchange|main|\d+)\b|[()#]", " ", n)).strip().lower(); return KEY.get(k, k)
N, B, st = {}, {}, collections.Counter()
for r in A:
    T, n = set(r["tags"]), (r["name"] or "").strip(); a = r["address"]
    if not re.fullmatch(r"[GC][A-Z2-7]{55}", a): continue
    if T & {"malicious", "unsafe"} or re.search(r"(?i)scam|fraud", n):
        if "malicious" in T or re.search(r"(?i)scam|fraud", n): B[a] = n[:80]; st["reported"] += 1
        continue
    kind = "exchange" if "exchange" in T else "custodian" if "custodian" in T else "issuer" if T & {"anchor", "issuer"} else "wallet" if "wallet" in T else None
    if kind and len(service(n)) > 1: N[a] = [service(n), n[:60], kind]; st[kind] += 1
print("directory", len(A), dict(st), flush=True); assert len(A) > 15_000 and st["exchange"] > 100
store.put("src/chain/directory_stellar.json", json.dumps({"as_of": time.strftime("%Y-%m-%d"), "source": "StellarExpert public directory", "url": "https://stellar.expert/directory", "licence": "MIT", "named": N, "reported": B}, separators=(",", ":")).encode())
