"""Which busy accounts on Ethereum are programs (lending pools, trading pools, bridges, coins) and not somebody's account: so money that reaches one is not said to have reached a person or an exchange,
and an account that pays into one is never taken for an exchange's customer. The names come from the makers' own published lists of their contracts, from the factory that made a trading pool, or from the name
the program itself gives on the blockchain. Writes src/chain/programs.json. Usage: programs.py DAY [DAY ...]   (days to read for busy accounts)"""
import datetime as dt, json, os, re, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(D, "..", "obliged_entities")); import store, duckdb
B = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"; U = "https://ethereum-rpc.publicnode.com"; USDT, USDC = "0xdac17f958d2ee523a2206206994597c13d831ec7", "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"; busy = set()
c = duckdb.connect(); c.execute("set threads=2; set memory_limit='3GB'; set temp_directory='/tmp/duckp'")
for d in sys.argv[1:]:
    x = subprocess.run(["curl", "-s", "--retry", "4", f"{B}?list-type=2&prefix=v1.0/eth/token_transfers/date={d}/"], capture_output=True, text=True).stdout; ks = re.findall(r"<Key>([^<]*parquet)", x)
    if not ks: print("no day", d, flush=True); continue
    c.execute(f"create or replace temp table x as select '0x'||right(lower(from_address),40) f, '0x'||right(lower(to_address),40) t, cast(value as double)/1e6 v from read_parquet({[B + k for k in ks]}) where lower(token_address) in ('{USDT}','{USDC}')")
    R = c.execute("select a from (select f a,t o,v from x union all select t,f,v from x) group by a having count(distinct o)>=40 or sum(v)>=3e7").fetchall(); busy |= {r[0] for r in R}; print(d, len(R), len(busy), flush=True)
def rpc(m):
    for t in range(7):
        try: z = json.load(urllib.request.urlopen(urllib.request.Request(U, json.dumps(m).encode(), {"content-type": "application/json", "user-agent": "curl/8.5.0"}), timeout=60)); return z if isinstance(z, list) else [z]
        except Exception as e: er = e; time.sleep(1.5 * (t + 1))
    raise SystemExit(f"node not answering: {str(er)[:80]}")
def many(q):
    P = [q[i:i + 50] for i in range(0, len(q), 50)]; out = {}; one = lambda p: {p[z["id"]][0]: z.get("result") for z in rpc([{"jsonrpc": "2.0", "id": i, "method": x[1], "params": x[2]} for i, x in enumerate(p)]) if z.get("id") is not None}
    with ThreadPoolExecutor(4) as ex: [out.update(r) for r in ex.map(one, P)]
    return out
def s(h):
    try: b = bytes.fromhex(h[2:]); n = int.from_bytes(b[32:64], "big"); return (b.rstrip(b"\0") if len(b) == 32 else b[64:64 + n]).decode("utf8")
    except Exception: return ""
ad = lambda h: "0x" + h[-40:] if h and len(h) == 66 and int(h, 16) else ""
# the makers' own lists: service, what it is, file, which entries of the file are the service's own programs
G = "https://raw.githubusercontent.com/"; SRC = [("Uniswap", "a place where coins are swapped", "Uniswap/sdks/main/sdks/sdk-core/src/addresses.ts", r"(?i)(router|manager|factory|quoter)\w*(address)?['\"]?\s*[:=]"), ("Uniswap", "a place where coins are swapped", "Uniswap/universal-router/main/deploy-addresses/mainnet.json", r"UniversalRouter"),
  ("Balancer", "a place where coins are swapped", "balancer/balancer-deployments/master/addresses/mainnet.json", r"\"Vault\""), ("LI.FI", "a service that swaps coins and moves them between blockchains", "lifinance/contracts/main/deployments/mainnet.json", r"LiFiDiamond|Executor|Proxy"),
  ("Across", "a bridge that moves coins between blockchains", "across-protocol/contracts/master/broadcast/deployed-addresses.json", r"SpokePool|HubPool"), ("Compound", "a lending pool", "compound-finance/comet/main/deployments/mainnet/usdc/roots.json", r"\"comet\""), ("Compound", "a lending pool", "compound-finance/comet/main/deployments/mainnet/usdt/roots.json", r"\"comet\""),
  ("CoW Protocol", "a place where coins are swapped", "cowprotocol/contracts/main/networks.json", r"address"), ("0x", "a service that swaps coins", "0xProject/0x-settler/master/README.md", r"settler address"), ("Odos", "a service that swaps coins", "odos-xyz/odos-router-v2/main/README.md", r"Ethereum"),
  ("Stargate", "a bridge that moves coins between blockchains", "stargate-protocol/stargate-v2/main/packages/stg-evm-v2/deployments/ethereum-mainnet/StargatePoolUSDC.json", r"\"address\""), ("Stargate", "a bridge that moves coins between blockchains", "stargate-protocol/stargate-v2/main/packages/stg-evm-v2/deployments/ethereum-mainnet/StargatePoolUSDT.json", r"\"address\""),
  ("Curve", "a place where coins are swapped", "curvefi/curve-js/master/src/constants/network_constants.ts", r"router|swap"), ("Curve", "a place where coins are swapped", "curvefi/curve-js/master/src/constants/pools/ethereum.ts", r"swap_address|deposit_address")]
SPARK = {"MORPHO": ("Morpho", "a lending pool"), "ETHENA_MINTER": ("Ethena", "the program that issues the USDe coin"), "USDS_PSM_WRAPPER": ("Sky", "the program that swaps USDC for the USDS coin"), "USDT_OFT": ("USDT0", "a bridge that moves USDT between blockchains"), "SPARK_VAULT_V2_SPUSDC": ("Spark", "a lending pool"), "SPARK_VAULT_V2_SPUSDT": ("Spark", "a lending pool"), "SUSDC": ("Spark", "a savings pool")}
P = {USDT: ("USDT", "the coin's own program"), USDC: ("USDC", "the coin's own program")}; got = {}
def fetch(u): r = subprocess.run(["curl", "-sfL", "--retry", "3", "--max-time", "60", u], capture_output=True, text=True); r.returncode and print("not read", u, flush=True); return r.stdout
for name, what, u, own in SRC:
    t = fetch(G + u); n = 0
    for m in re.finditer(r"0x[0-9a-fA-F]{40}(?![0-9a-fA-F])", t):
        if re.search(own, t[max(0, m.start() - 90):m.start()]): n += P.setdefault(m.group(0).lower(), (name, what)) == (name, what)
    got[name] = got.get(name, 0) + n
t = fetch(G + "sparkdotfi/spark-address-registry/master/src/Ethereum.sol")
for k, a in re.findall(r"constant\s+(\w+)\s*=\s*(0x[0-9a-fA-F]{40})", t):
    if k in SPARK: P.setdefault(a.lower(), SPARK[k]); got["Spark registry"] = got.get("Spark registry", 0) + 1
t = fetch(G + "Instadapp/fluid-contracts-public/main/deployments/deployments.md")
m = re.search(r"(?m)^### Liquidity\s*$.*?mainnet \| (0x[0-9a-fA-F]{40})", t, re.S)
if m: P.setdefault(m.group(1).lower(), ("Fluid", "a lending pool")); got["Fluid"] = 1
CO = {a: v for x in json.load(open(os.path.join(D, "nodes.json"))).values() for a, v in x.get("coins", {}).items()}   # the dollar coins themselves on the other blockchains
for f in ("evm_month.py", "bnb_month.py"): CO.update({a: [int(k)] for a, k in re.findall(r'"(0x[0-9a-f]{40})": ([12])\b', open(os.path.join(D, f)).read())})
for a, v in CO.items(): v[0] in (1, 2) and P.setdefault(a.lower(), ("USDT" if v[0] == 1 else "USDC", "the coin's own program"))
print("named by their makers", got, flush=True)
FACT = {"0x1f98431c8ad98523631ae4a59f267346ea31f984": "Uniswap", "0x5c69bee701ef814a2b6a3edd4b1652cb9cc5aa6f": "Uniswap", "0xc0aee478e3658e2610c5f7a4a2e1777ce9e4f2ac": "SushiSwap"}
SELF = [(r"^Aave\b", "Aave", "a lending pool"), (r"^Spark\b", "Spark", "a lending pool"), (r"^Compound\b", "Compound", "a lending pool"), (r"^Curve\b", "Curve", "a place where coins are swapped"), (r"-LP$|^S\*", "Stargate", "a bridge that moves coins between blockchains"), (r"^yv|\byVault\b|^Yearn", "Yearn", "a savings pool"), (r"^Uniswap", "Uniswap", "a place where coins are swapped"), (r"^Syrup", "Maple", "a lending pool"), (r"^Balancer", "Balancer", "a place where coins are swapped"), (r"^PayPool$", "Curve", "a place where coins are swapped")]
L = sorted(busy | set(P)); C = many([(a, "eth_getCode", [a, "latest"]) for a in L]); K = [a for a in L if C.get(a) not in (None, "0x") and not C[a].startswith("0xef01")]; print("busy accounts", len(L), "answered", sum(v is not None for v in C.values()), "programs", len(K), flush=True)
R = many([((a, k), "eth_call", [{"to": a, "data": d}, "latest"]) for a in K for k, d in {"name": "0x06fdde03", "symbol": "0x95d89b41", "factory": "0xc45a0155"}.items()]); said = 0
for a in K:
    f, n = ad(R.get((a, "factory"))), s(R.get((a, "name")) or "").strip()
    if a in P: continue
    if f in FACT: P[a] = (FACT[f], "a place where coins are swapped"); continue
    if n and R.get((a, "symbol")): P[a] = next(((w, x) for r, w, x in SELF if re.search(r, n)), None) or ((not re.search(r"(?i)http|twitter|t\.me|\.com", n) and re.sub(r"[^\w .,&+/\-]", "", n)[:50].strip()) or "Unnamed coin", "a coin or a pool, by the name it gives itself"); said += 1
P = {a: v for a, v in P.items() if a in K or a not in C or v[1] == "the coin's own program"}; print("named", len(P), "by the name they give themselves", said, flush=True); assert len(P) > 300 and P.get("0x23878914efe38d27c4d67ab83ed1b93a74d4086a", ("",))[0] == "Aave"
store.put("src/chain/programs.json", json.dumps({"as_of": time.strftime("%Y-%m-%d", time.gmtime()), "programs": {a: list(v) for a, v in sorted(P.items())}, "not_named": sorted(a for a in K if a not in P and len(C[a]) > 2400)}, separators=(",", ":")).encode())
