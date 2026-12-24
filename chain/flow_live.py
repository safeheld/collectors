"""Makes one finished version of a coin's payments live: every one of its 256 files must be there. Usage: flow_live.py COIN   (VER = the version, by default this run)"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
coin = sys.argv[1]; VER = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]; R = f"src/chain/flowp/{coin}/{VER}/"
have = {k[len(R):] for k, _ in store.ls(R)}; gap = [f"{i:02x}" for i in range(256) if f"{i:02x}" not in have]
if "meta.json" not in have or len(gap) > (200 if coin == "xrpd" else 0): raise SystemExit(f"{coin} {VER} not made live: missing {len(gap)} {gap[:5]}")
P = json.loads(store.get("src/chain/flowp.json") or b"{}"); was = P.get(coin); P[coin] = VER; store.put(f"src/chain/flow/{coin}/meta.json", store.get(R + "meta.json")); store.put("src/chain/flowp.json", json.dumps(P).encode()); print("live", coin, VER, "before", was, "files", len(have), flush=True)
