"""One line per exchange from the matched accounts: how many customer accounts, how much reached the exchange through them, over what dates, and how many of them dealt
directly with an account printed on a US sanctions list. Counts and totals per exchange only; no account is printed. Reads what the naming scripts stored."""
import collections, gzip, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
from concurrent.futures import ThreadPoolExecutor
def lines(key):
    b = store.get(key); return [json.loads(l) for l in gzip.decompress(b).decode().split("\n") if l] if b else []
def meta(k):
    b = store.get(k); return json.loads(b) if b else {}
W = {w["a"].lower() if w["a"].startswith("0x") else w["a"]: w for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"]}
S = {}; per = {}
# one address is one account, however many blockchains of the Ethereum kind it is used on
U = collections.Counter()
def uniq(k):
    Z = collections.defaultdict(set)
    for ch in ("eth", "arb", "base", "bnb"):
        for r in lines(f"src/chain/named/{ch}/{k:02x}.jl.gz"): Z[r[1]].add(r[0])
    return {e: len(v) for e, v in Z.items()}
with ThreadPoolExecutor(12) as ex:
    for R in ex.map(uniq, range(256)): U.update(R)
for ch, unit in (("eth", "usd"), ("tron", "usd"), ("arb", "usd"), ("base", "usd"), ("bnb", "usd"), ("btc", "btc")):
    m = meta(f"src/chain/named/{ch}/meta.json")
    if not m: continue
    per[ch] = [m["from"], m["to"]]
    def one(k):
        R = collections.defaultdict(lambda: {"confirmed": 0, "probable": 0, "in": 0.0, "first": "9", "last": "0", "x": 0, "x_from": 0.0, "x_to": 0.0, "x_after": 0, "parties": collections.Counter()}); X = collections.defaultdict(list)
        for r in lines(f"src/chain/exposure/{ch}/{k:02x}.jl.gz"):
            if r[1] == 1: X[r[0]].append(r)
        for r in lines(f"src/chain/named/{ch}/{k:02x}.jl.gz"):
            s = R[r[1]]; s["confirmed" if r[2] == 1 else "probable"] += 1; s["in"] += (r[4] if ch != "btc" else r[3]) or 0; f, l = (r[6], r[7]) if ch != "btc" else (r[5], r[6]); s["first"] = min(s["first"], f); s["last"] = max(s["last"], l)
            if r[0] in X:
                s["x"] += 1; after = False
                for q in X[r[0]]:
                    w = W.get(("0x" if ch in ("eth", "arb", "base", "bnb") else "") + q[3], {}); s["x_from" if q[2] == "in" else "x_to"] += q[5] or 0; w.get("n") and s["parties"].update({w["n"]: q[5] or 0}); after |= bool(w.get("d") and q[8] >= w["d"])
                s["x_after"] += after
        return R
    with ThreadPoolExecutor(16) as ex:
        for R in ex.map(one, range(256)):
            for e, s in R.items():
                t = S.setdefault(e, {}).setdefault(ch, None)
                if t is None: S[e][ch] = {**s, "unit": unit}; continue
                for f in ("confirmed", "probable", "in", "x", "x_from", "x_to", "x_after"): t[f] += s[f]
                t["first"] = min(t["first"], s["first"]); t["last"] = max(t["last"], s["last"]); t["parties"] += s["parties"]
for e, C in S.items():
    for t in C.values():
        for f in ("in", "x_from", "x_to"): t[f] = round(t[f], 0 if t["unit"] == "usd" else 3)
        t["parties"] = [[n, round(v)] for n, v in t["parties"].most_common(5)]
store.put("src/chain/service_stats.json", json.dumps({"as_of": time.strftime("%Y-%m-%d"), "programs": all((meta(f"src/chain/named/{ch}/meta.json") or {}).get("programs") for ch in ("eth", "arb")), "period": per, "services": S, "accounts": {e: U[e] + sum(t["confirmed"] + t["probable"] for ch, t in C.items() if ch in ("tron", "btc")) for e, C in S.items()}}, ensure_ascii=False).encode())
print("accounts in all, each address once", sum(U.values()) + sum(t["confirmed"] + t["probable"] for C in S.values() for ch, t in C.items() if ch in ("tron", "btc")), flush=True)
for e, C in sorted(S.items(), key=lambda x: -sum(t["confirmed"] for t in x[1].values())): print(e, {ch: (t["confirmed"], t["probable"], t["in"], "dealt with a listed account", t["x"]) for ch, t in C.items()}, flush=True)
