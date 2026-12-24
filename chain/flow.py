"""Who paid whom, one account at a time: for every account, the totals in and out and its largest counterparties each way, with the exchange or the sanctions
list entry behind each counterparty where that is known. 65,536 pieces, so one account is read in a moment, saved 256 to a file (graph/pack.py), because every file saved costs money:
256 files a coin. chain/flow_live.py makes a finished version live. "nodes" is the many smaller blockchains together: one read answers for all of them, each account's line carries the blockchain.
Usage: flow.py eth|arb|base|bnb|ethn|arbn|basen|bnbn|hl|tron|xrp|xrpd|ton|stellar|nodes DIR-WITH-PARQUET PART PARTS   (PARTS divides 256)"""
import csv, gzip, hashlib, io, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store, duckdb, pyarrow as pa
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "graph")); from pack import pack; RUN = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]
from concurrent.futures import ThreadPoolExecutor
chain, src, part, parts = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); assert 256 % parts == 0; TOP = 60; evm = chain not in ("tron", "xrp", "xrpd", "ton", "stellar"); stellar = chain == "stellar"; xrp = chain in ("xrp", "xrpd"); ton = chain == "ton"
AL = "rpshnaf39wBUDNEGHJKLM4PQRST7VWXYZ2bcdeCg65jkm8oFqi1tuvAxyz" if xrp else "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"; VER = 0 if xrp else 0x41; IX = {c: i for i, c in enumerate(AL)}
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8): c = (c << 1 ^ 0x1021) & 0xffff if c & 0x8000 else c << 1 & 0xffff
    return c
def raw(a):
    if evm: assert len(a) == 42; return bytes.fromhex(a[2:])
    if ton:   # 0:HEX, or the 48-character form wallets show (two marker bytes, the 32-byte account, two check bytes)
        if a[:2] == "0:": b = bytes.fromhex(a[2:]); assert len(b) == 32; return b
        import base64; b = base64.urlsafe_b64decode(a.replace("+", "-").replace("/", "_")); assert len(a) == 48 and len(b) == 36 and b[1] == 0; return b[2:34]
    if stellar:   # G... account or C... contract: kept as the 32-byte key and then the version byte
        import base64; b = base64.b32decode(a); assert len(a) == 56 and len(b) == 35 and crc(b[:33]) == b[33] | b[34] << 8; return b[1:33] + b[:1]
    n = 0
    for ch in a: n = n * 58 + IX[ch]
    b = n.to_bytes(25, "big"); assert b[0] == VER and hashlib.sha256(hashlib.sha256(b[:21]).digest()).digest()[:4] == b[21:]; return b[1:21]
def text(b):
    if evm or ton: return b.hex()
    if stellar: import base64; p = b[32:] + b[:32]; k = crc(p); return base64.b32encode(p + bytes([k & 255, k >> 8])).decode()
    p = bytes([VER]) + b; n = int.from_bytes(p + hashlib.sha256(hashlib.sha256(p).digest()).digest()[:4], "big"); s = ""
    while n: n, r = divmod(n, 58); s = AL[r] + s
    return AL[0] * (len(p) - len(p.lstrip(b"\0"))) + s
lab = {}; own = {"ethn": "eth", "arbn": "arb", "basen": "base", "bnbn": "bnb"}; coin = chain; chain = own.get(chain, chain); DP = 4 if coin in own else 0; NUM = (lambda v: float(f"{v:.8g}")) if DP else int   # a blockchain's own coin moves between the same accounts, and so the same names, as the dollar coins there
def named(k, chain=chain):
    d = store.get(f"src/chain/named/{chain}/{k:02x}.jl.gz"); return [json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l] if d else []
def pub(k):
    d = store.get(f"src/chain/published/{k:02x}.jl.gz"); return [json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l] if d else []
need = None   # only the names of accounts that appear in these payments are kept: a small blockchain then runs in little memory
if evm and os.environ.get("SMALL"):
    q = duckdb.connect(); q.execute("set memory_limit='1GB'; set temp_directory='/tmp/duck'"); need = {bytes(x[0]) for x in q.execute(f"select f from read_parquet('{src}/**/*.parquet') union select t from read_parquet('{src}/**/*.parquet')").fetchall()}; q.close(); print("accounts in these payments", len(need), flush=True)
with ThreadPoolExecutor(2 if need else 12) as ex:
    if chain in ("arb", "base", "bnb", "hl", "nodes"):   # the same address is the same account on every blockchain of this kind: what Ethereum shows about it holds here, unless this blockchain says otherwise
        for R in (named(k, "eth") for k in range(256)) if need is not None else ex.map(lambda k: named(k, "eth"), range(256)):
            for r in R:
                if r[2] == 1 and (need is None or bytes.fromhex(r[0]) in need): lab[bytes.fromhex(r[0])] = r[1]
    for R in ex.map(named, range(256)):
        for r in R: lab[bytes.fromhex(r[0]) if evm else raw(r[0])] = r[1]          # customer account at an exchange
    for R in ex.map(pub, range(256)):
        for r in R:
            if (evm and r[0].startswith("0x") and len(r[0]) == 42) or (chain == "tron" and r[0][0] == "T" and len(r[0]) == 34) or (ton and "TON" in str(r[2])) or (stellar and r[0][0] in "GC" and len(r[0]) == 56) or (xrp and r[0][0] == "r" and 25 <= len(r[0]) <= 35 and "XRP" in str(r[2])):
                try: lab.setdefault(raw(r[0]), "=" + r[1])                                    # "=": the exchange's own address
                except (AssertionError, KeyError, OverflowError, ValueError): pass
if evm:
    for r in csv.DictReader(io.StringIO(store.get("src/chain/collecting_eth.csv").decode())): lab[raw(r["address"])] = "=" + r["exchange"]
    for k in {"eth", chain}:
        d = store.get(f"src/chain/collecting_{k}_learned.json")
        for a, x, _ in json.loads(d) if d else []: lab[bytes.fromhex(a)] = "=" + x
if stellar:   # the network's public directory (chain/stellar_names.py): exchanges by name, and accounts reported there as fraud
    d = json.loads(store.get("src/chain/directory_stellar.json"))
    for a, n in d["reported"].items(): lab[raw(a)] = "~" + n[:40]
    for a, (k, n, t) in d["named"].items():
        if t in ("exchange", "custodian"): lab[raw(a)] = "=" + k
if chain == "tron":
    for a, x in json.loads(store.get("src/chain/collecting_tron_learned.json") or b"[]"): lab[bytes.fromhex(a)] = "=" + x
for w in json.loads(store.get("src/serve/sanctions/wallets.json"))["wallets"]:
    try: lab[raw(w["a"])] = "!" + w["b"]                                                       # "!": on a sanctions list
    except Exception: pass
print("labels", len(lab), flush=True)
c = duckdb.connect("/tmp/f.db"); c.execute(f"set memory_limit='{os.environ.get('SMALL') or 11}GB'; set temp_directory='/tmp/duck'; set preserve_insertion_order=false")
c.register("g_", pa.table({"a": pa.array(list(lab), pa.binary()), "g": list(lab.values())})); c.execute("create table g as select * from g_"); del lab
w = 256 // parts; lo, hi = part * w, (part + 1) * w; B = lambda x: f"'\\x{x:02X}'::blob"
rng = lambda col: f"{col}>={B(lo)}" + (f" and {col}<{B(hi)}" if hi < 256 else "")
FN = "regexp_extract(filename, '([a-z0-9]+)-\\d{4}-\\d\\d\\.parquet$', 1)" if coin == "nodes" else "''"; RP = f"read_parquet('{src}/**/*.parquet'{', filename=true' if coin == 'nodes' else ''})"
c.execute(f"""create table m as select * from (select t a, {FN} c, 0 d, f p, sum(v) v, sum(n) n, min(t0) t0, max(t1) t1 from {RP} where {rng('t')} group by 1,2,3,4
  union all select f, {FN}, 1, t, sum(v), sum(n), min(t0), max(t1) from {RP} where {rng('f')} group by 1,2,3,4)""")
print("rows", c.execute("select count(*), count(distinct a) from m").fetchone(), flush=True)
c.execute("create table tot as select a, c, d, sum(v) v, sum(n) n, count(*) k, min(t0) t0, max(t1) t1 from m group by 1,2,3")
c.execute(f"create table top as select m.*, g.g from (select *, row_number() over (partition by a,c,d order by v desc) r from m) m left join g on m.p=g.a where r<={TOP} or g.g like '!%'")
print("kept", c.execute("select count(*) from top").fetchone(), flush=True); day = lambda x: "strftime(" + x + ",'%Y%m%d')"
UP = ThreadPoolExecutor(24)
def one(h):   # one of 256 slices by first byte, saved as one file of 256 pieces by second byte
    k = c.cursor(); q = f"a>={B(h)}" + (f" and a<{B(h + 1)}" if h < 255 else ""); T, F = {}, {}
    for a, ch, d, v, n, m, t0, t1 in k.execute(f"select a,c,d,round(v,{DP}),n,k,{day('t0')},{day('t1')} from tot where {q}").fetchall(): T.setdefault((a, ch), [None, None])[d] = [NUM(v), int(n), m, t0, t1]
    P = {}
    for a, ch, d, p, v, n, t0, t1, g in k.execute(f"select a,c,d,p,round(v,{DP}),n,{day('t0')},{day('t1')},g from top where {q} order by v desc").fetchall(): P.setdefault((a, ch), [[], []])[d].append([text(p), NUM(v), int(n), t0, t1, g] if g else [text(p), NUM(v), int(n), t0, t1])
    for (a, ch), t in T.items(): F.setdefault(f"{a[1]:02x}", []).append(json.dumps([text(a) + (f".{ch}" if ch else ""), *t, *P.get((a, ch), [[], []])], separators=(",", ":")))
    if F: store.put(f"src/chain/flowp/{coin}/{RUN}/{h:02x}", pack(dict(zip(F, UP.map(lambda x: gzip.compress(("\n".join(sorted(x)) + "\n").encode(), 6), F.values())))))
    return len(T)
with ThreadPoolExecutor(3) as ex: n = sum(ex.map(one, range(lo, hi)))
a, b = c.execute("select strftime(min(t0),'%Y-%m-%d'),strftime(max(t1),'%Y-%m-%d') from tot").fetchone()
if part == 0: store.put(f"src/chain/flowp/{coin}/{RUN}/meta.json", json.dumps({"from": a, "to": b, **({"blockchains": [x[0] for x in c.execute("select distinct c from tot order by 1").fetchall()]} if coin == "nodes" else {}), "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
print("accounts written", n, a, b, flush=True)
