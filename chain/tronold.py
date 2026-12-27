"""Dollar-coin (USDT) payments on Tron before the year we hold whole (chain/flow/tron), read only for the accounts on sanctions lists and the accounts reported in public: who paid them and whom they paid, and which of
them is an exchange, an exchange's customer account or a listed party. Read account by account from the public TronGrid service at a gentle rate, no account needed. An account with more than 12,000 older payments is a business:
its newest 12,000 are read and the line says so. Writes src/chain/tronold/listed.jl.gz, one line an account. Prints counts only.   Usage: tronold.py [test N]"""
import collections, datetime as dt, gzip, hashlib, json, os, re, sys, time, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
import http.client, ssl
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"; USDT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"; TEST = int(sys.argv[2]) if len(sys.argv) > 2 else 0; TR = re.compile(r"T[1-9A-HJ-NP-Za-km-z]{33}$")
AL = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def hx(a):
    n = 0
    for ch in a: n = n * 58 + AL.index(ch)
    return n.to_bytes(25, "big")[1:21].hex()
gap, last, C = 1.1, 0.0, None
def ask(path):
    global gap, last, C
    for t in range(12):
        time.sleep(max(0, last + gap - time.time())); last = time.time()
        try:
            C = C or http.client.HTTPSConnection("api.trongrid.io", timeout=60, context=ssl.create_default_context()); C.request("GET", path, headers={"accept": "application/json", "user-agent": UA, "accept-encoding": "gzip"}); r = C.getresponse(); b = r.read()
            if r.getheader("content-encoding") == "gzip": b = gzip.decompress(b)
            if r.status == 200: gap = max(0.8, gap * 0.98); return json.loads(b)
            if r.status in (403, 429): gap = min(8, gap * 1.5); time.sleep(10 * (t + 1))
            elif r.status == 400: return {}
        except (OSError, ValueError, http.client.HTTPException): C = None; time.sleep(3 * (t + 1))
    raise SystemExit("the service stopped answering: nothing written")
W = json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"]; LISTED = {w["a"]: w["b"] for w in W if TR.match(w["a"])}
L = set(LISTED) | {r["a"] for r in (json.loads(l) for l in gzip.decompress(store.get("src/watchlists/crime_wallets.jl.gz")).decode().split("\n") if l) if TR.match(r["a"])}
upto = json.loads(store.get("src/chain/flow/tron/meta.json"))["from"]; end = int(dt.datetime.fromisoformat(upto + "T00:00:00+00:00").timestamp() * 1000) - 1; day = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
print("accounts looked for", len(L), "older than", upto, flush=True); st = collections.Counter(); A = {}
for i, a in enumerate(sorted(L)[:TEST or None]):
    P = ({}, {}); q = {"contract_address": USDT, "only_confirmed": "true", "limit": 200, "order_by": "block_timestamp,desc", "max_timestamp": end}; n = 0; cut = False; fp = None
    while True:
        j = ask(f"/v1/accounts/{a}/transactions/trc20?" + urllib.parse.urlencode({**q, **({"fingerprint": fp} if fp else {})})); D = j.get("data") or []
        for x in D:
            if x.get("type") not in (None, "Transfer") or (x.get("token_info") or {}).get("address") not in (None, USDT): continue
            v = int(x["value"]) / 1e6; n += 1
            if v < 1 or x["from"] == x["to"]: continue
            way, o = (0, x["to"]) if x["from"] == a else (1, x["from"]) if x["to"] == a else (None, None)
            if way is None: continue
            d = day(x["block_timestamp"]); r = P[way].setdefault(o, [0.0, 0, d, d]); r[0] += v; r[1] += 1; r[2] = min(r[2], d); r[3] = max(r[3], d)
        fp = (j.get("meta") or {}).get("fingerprint")
        if not D or not fp: break
        if n >= 12000: cut = True; break
    st["accounts read"] += 1; st["payments read"] += n; st["busy accounts, newest part only"] += cut
    if P[0] or P[1]: A[a] = (P, cut)
    if i % 50 == 49: print(i + 1, dict(st), "with payments", len(A), flush=True)
need = {o for P, _ in A.values() for S in P for o in S}; TAG = {}; print("other accounts", len(need), flush=True)
from concurrent.futures import ThreadPoolExecutor
learned = {a: x for a, x in json.loads(store.get("src/chain/collecting_tron_learned.json") or b"[]")}
def rows(k, what, need): d = store.get(f"src/chain/{what}/{k:02x}.jl.gz"); return [r for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l) if r[0] in need] if d else []
def tag(need):
    with ThreadPoolExecutor(8) as ex:
        for R in ex.map(lambda k: rows(k, "named/tron", need), range(256)):
            for r in R: TAG[r[0]] = r[1]             # a customer's account at an exchange
        for R in ex.map(lambda k: rows(k, "published", need), range(256)):
            for r in R: TAG[r[0]] = "=" + r[1]       # an exchange's own account
    for o in need:
        if learned.get(hx(o)): TAG[o] = "=" + learned[hx(o)]
        if o in LISTED: TAG[o] = "!" + LISTED[o]
tag(need)
# one step on: an account that shows no exchange itself, but whose money came from or went to one through a single private account in between
named = lambda o: TAG.get(o, "!")[0] not in "!~"; NEXT = {}; asked = {}
def onward(c, out, since, till):   # the newest 600 payments of the account in between, going the same way, at the right time
    k = (c, out)
    if k not in asked:
        T = collections.defaultdict(lambda: [0.0, None, None]); fp = None
        for _ in range(3):
            j = ask(f"/v1/accounts/{c}/transactions/trc20?" + urllib.parse.urlencode({"contract_address": USDT, "only_confirmed": "true", "limit": 200, "only_from" if out else "only_to": "true", **({"min_timestamp": since} if out else {"max_timestamp": till}), **({"fingerprint": fp} if fp else {})}))
            for x in j.get("data") or []:
                v, o, d = int(x["value"]) / 1e6, x["to" if out else "from"], day(x["block_timestamp"])
                if v >= 1 and o != c: q = T[o]; q[0] += v; q[1] = min(q[1] or d, d); q[2] = max(q[2] or d, d)
            fp = (j.get("meta") or {}).get("fingerprint")
            if not fp or not j.get("data"): break
        asked[k] = {} if len(T) > 150 else {o: tuple(q) for o, q in T.items()}   # an account that deals with this many is a business of its own: nothing is said through it
    return asked[k]
ms = lambda d: int(dt.datetime.fromisoformat(d + "T00:00:00+00:00").timestamp() * 1000)
for a, (P, cut) in A.items():
    if any(named(o) for S in P for o in S) or cut: continue
    for w in (0, 1):
        for o, q in sorted(((o, q) for o, q in P[w].items() if o not in TAG), key=lambda x: -x[1][0])[:5]: NEXT.setdefault(a, []).append((w, o, q, onward(o, w == 0, ms(q[2]), ms(q[3]) + 864 * 10 ** 5)))
far = {x for L in NEXT.values() for *_, T in L for x in T} - set(TAG); print("looked one step on for", len(NEXT), "accounts, others there", len(far), flush=True); tag(far)
def step(a):
    R = []
    for w, o, q, T in NEXT.get(a, []):
        for x, (v, f, z) in T.items():
            if named(x): R.append([w, o, TAG[x], round(min(v, q[0])), f, z])
    return sorted(R, key=lambda x: -x[3])[:6]
out = []
for a in sorted(A):
    P, cut = A[a]; S = [sorted(((o, *r) for o, r in P[w].items()), key=lambda x: -x[1]) for w in (1, 0)]; row = [a] + [[round(sum(x[1] for x in s)), sum(x[2] for x in s), len(s), min(x[3] for x in s), max(x[4] for x in s)] if s else None for s in S]; sv = False
    for s in S: sv |= any(TAG.get(x[0], "!")[0] != "!" for x in s); row.append([[x[0], round(x[1]), x[2], x[3], x[4], TAG.get(x[0], 0)] for x in [*[x for x in s if x[0] in TAG][:15], *[x for x in s if x[0] not in TAG][:10]]])
    on = step(a); st["one step from an exchange"] += bool(on); st["sanctioned, one step from an exchange"] += bool(on) and a in LISTED
    out.append(json.dumps(row + [1 if cut else 0, on], separators=(",", ":"))); st["with an exchange named"] += sv; st["sanctioned"] += a in LISTED; st["sanctioned, with an exchange named"] += sv and a in LISTED
print({**st, "with older payments": len(A)}, flush=True)
if TEST: print("trial: nothing written"); sys.exit()
if len(A) < 150: raise SystemExit("too few: nothing written")
store.put("src/chain/tronold/listed.jl.gz", gzip.compress(("\n".join(out) + "\n").encode())); store.put("src/chain/tronold/meta.json", json.dumps({"to": upto, **st, "built": time.strftime("%Y-%m-%d")}).encode())
