"""More owners that publish their own addresses, for chain/published.py. Every entry is (key, link, function, date), the shape of LISTS there: the function takes the page's bytes and gives the addresses.
To use it, two lines in published.py just before "for who, u, read, day in LISTS:"
    import published_more as more; LISTS += more.lists(); old = good; good = lambda a: more.NETS.get(a) or more.NETS.get(key(a)) or old(a)
lists() = exchanges, custodians and companies. sites() = the same shape for websites proved to control an account on Stellar or the XRP Ledger: these are NOT exchanges, so they belong with the Stellar directory, not under src/chain/published.
Only sources whose terms were read on 27 December 2026: an open licence (HTX, MIT), or published by the owner for anybody to check with no ban found. Standard library only. Test: python3 published_more.py [sites]"""
import base64, binascii, collections, csv, hashlib, html, io, json, os, re, subprocess, sys, time, tomllib, urllib.parse, zipfile
from concurrent.futures import ThreadPoolExecutor
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; today = time.strftime("%Y-%m-%d", time.gmtime()); NETS = {}
CODE = {"bitcoin": "BTC", "tron": "TRX", "solana": "SOL", "dogecoin": "DOGE", "litecoin": "LTC", "bitcoin-cash": "BCH", "xrp": "XRP", "stellar": "XLM", "cardano": "ADA", "aptos": "APTOS", "algorand": "ALGO", "hedera": "HBAR", "polkadot": "DOT", "zcash": "ZEC", "tezos": "XTZ", "cosmos": "ATOM", "hyperliquid": "HYPERLIQUID"}
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"; XRPL = "rpshnaf39wBUDNEGHJKLM4PQRST7VWXYZ2bcdeCg65jkm8oFqi1tuvAxyz"; B32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
def keccak(m):
    M = (1 << 64) - 1; rot = lambda x, n: ((x << n) | (x >> (64 - n))) & M if n else x; RC, r = [], 1
    for _ in range(24):
        c = 0
        for j in range(7):
            if r & 1: c ^= 1 << ((1 << j) - 1)
            r = (r << 1) ^ (0x171 if r & 0x80 else 0)
        RC.append(c)
    A = [[0] * 5 for _ in range(5)]; p = bytearray(m) + b"\x01"; p += b"\0" * (-len(p) % 136); p[-1] |= 0x80
    for o in range(0, len(p), 136):
        for i in range(17): A[i % 5][i // 5] ^= int.from_bytes(p[o + 8 * i:o + 8 * i + 8], "little")
        for rc in RC:
            C = [A[x][0] ^ A[x][1] ^ A[x][2] ^ A[x][3] ^ A[x][4] for x in range(5)]; D = [C[x - 1] ^ rot(C[(x + 1) % 5], 1) for x in range(5)]; A = [[A[x][y] ^ D[x] for y in range(5)] for x in range(5)]
            x, y, cur = 1, 0, A[1][0]
            for t in range(24): x, y = y, (2 * x + 3 * y) % 5; cur, A[x][y] = A[x][y], rot(cur, (t + 1) * (t + 2) // 2 % 64)
            A = [[A[x][y] ^ (~A[(x + 1) % 5][y] & M & A[(x + 2) % 5][y]) for y in range(5)] for x in range(5)]; A[0][0] ^= rc
    return b"".join(A[i % 5][i // 5].to_bytes(8, "little") for i in range(4)).hex()
def raw(a, al=B58):
    n = 0
    for c in a: n = n * 58 + al.index(c)
    return b"\0" * (len(a) - len(a.lstrip(al[0]))) + n.to_bytes((n.bit_length() + 7) // 8, "big")
sha = lambda b: hashlib.sha256(b).digest()
def c58(a, vers=None, al=B58, size=25):   # base58 with four check bytes
    b = raw(a, al); return len(b) == size and sha(sha(b[:-4]))[:4] == b[-4:] and (vers is None or b[0] in vers)
def bech(a, hrps=None):
    if a != a.lower() and a != a.upper(): return False
    a = a.lower(); h, d = a.rsplit("1", 1)
    if hrps and h not in hrps: return False
    v = [ord(c) >> 5 for c in h] + [0] + [ord(c) & 31 for c in h] + [B32.index(c) for c in d]; k = 1
    for x in v:
        t = k >> 25; k = (k & 0x1ffffff) << 5 ^ x
        for i, g in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)): k ^= g if t >> i & 1 else 0
    return k in (1, 0x2bc830a3)
def cash(a, pre="bitcoincash"):
    a = a.lower(); a = a.split(":")[1] if ":" in a else a; v = [ord(c) & 31 for c in pre] + [0] + [B32.index(c) for c in a]; k = 1
    for x in v:
        t = k >> 35; k = (k & 0x07ffffffff) << 5 ^ x
        for i, g in enumerate((0x98f2bc8e61, 0x79b76d99e2, 0xf33e5fb3c4, 0xae2eabe2a8, 0x1e4f43e470)): k ^= g if t >> i & 1 else 0
    return k ^ 1 == 0
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8): c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xffff
    return c
def evm(a):
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", a): return None
    h = a[2:]
    if h in (h.lower(), h.upper()): return "form"
    k = keccak(h.lower().encode()); return "digits" if h == "".join(c.upper() if c.isalpha() and int(k[i], 16) > 7 else c for i, c in enumerate(h.lower())) else None
EVM = {"ethereum", "bnb", "arbitrum", "base", "polygon", "optimism", "avalanche", "sonic", "celo", "linea", "zksync", "scroll", "opbnb", "berachain", "kaia", "kava-evm", "robinhood", "manta", "hyperevm", "sei-evm", "plume", "plasma", "arc", "stable", "monad", "0g", "ronin", "zircuit", "worldchain", "gnosis",
       "fantom", "chiliz", "unichain", "ink", "mantle", "blast", "evm", "eclipse-evm", "tempo", "soneium", "callisto", "songbird", "energi", "megaeth-evm", "bob", "etherlink", "metis", "mode", "merlin", "core", "xdc", "harmony", "moonbeam", "ethereum-classic", "lisk", "swellchain", "katana", "codex", "abstract", "story", "cronos", "flare", "rootstock", "b2", "bitlayer", "filecoin-evm", "polygon-zkevm", "boba", "aurora", "taiko", "conflux", "x-layer", "megaeth", "morph", "camp", "injective-evm", "hemi", "hashkey-chain", "hyperliquid", "sophon", "cyber", "energy-web", "corn", "goat", "bitlayer-evm"}
COSMOS = {"cosmos": "cosmos", "axelar": "axelar", "terra-classic": "terra", "injective": "inj", "allora": "allo", "nillion": "nillion", "fetch": "fetch", "sei": "sei", "celestia": "celestia", "osmosis": "osmo", "dydx": "dydx", "thorchain": "thor", "kava": "kava", "noble": "noble", "bnb-beacon": "bnb", "secret": "secret", "provenance": "pb", "band": "band", "elrond": "erd", "kyve": "kyve", "coreum": "core", "babylon": "bbn", "stacks-none": "none"}
def check(net, a):
    try:
        if net in EVM: return evm(a)
        ok = None
        if net == "bitcoin": ok = bech(a, ("bc",)) if a.lower().startswith("bc1") else c58(a, (0, 5))
        elif net == "litecoin": ok = bech(a, ("ltc",)) if a.lower().startswith("ltc1") else c58(a, (48, 50, 5))
        elif net == "dogecoin": ok = c58(a, (30, 22))
        elif net == "dash": ok = c58(a, (76, 16))
        elif net == "tron": ok = c58(a, (65,)) and a[0] == "T"
        elif net == "bitcoin-cash": ok = c58(a, (0, 5)) if a[0] in "13" else cash(a)
        elif net == "bitcoin-sv": ok = c58(a, (0, 5))
        elif net == "zcash": ok = bech(a) if a[0] in "uz" else c58(a, None, size=26) and a[0] == "t"
        elif net == "xrp": ok = c58(a.split(":")[0], (0,), XRPL)
        elif net == "tezos": ok = c58(a, None, size=27)
        elif net == "stellar": b = base64.b32decode(a + "=" * (-len(a) % 8)); ok = len(b) == 35 and crc16(b[:-2]) == int.from_bytes(b[-2:], "little") and a[0] in "GMC"
        elif net == "algorand": b = base64.b32decode(a + "=" * (-len(a) % 8)); ok = len(b) == 36 and hashlib.new("sha512_256", b[:32]).digest()[-4:] == b[32:]
        elif net == "ton":
            if re.fullmatch(r"-?\d:[0-9a-fA-F]{64}", a): return "form"
            b = base64.urlsafe_b64decode(a.replace("+", "-").replace("/", "_")); ok = len(b) == 36 and crc16(b[:34]) == int.from_bytes(b[34:], "big")
        elif net == "cardano": ok = bech(a, ("addr", "stake")) if a.startswith(("addr1", "stake1")) else (raw(a) and len(raw(a)) > 30)
        elif net in ("polkadot", "polkadot-assethub", "kusama", "enjin", "bittensor", "substrate"): b = raw(a); n = 2 if len(b) in (35, 36) else 2; ok = len(b) in (35, 36) and hashlib.blake2b(b"SS58PRE" + b[:-2], digest_size=64).digest()[:2] == b[-2:]
        elif net in COSMOS: ok = bech(a, (COSMOS[net],))
        elif net == "avalanche-x": ok = bech(a.split("-")[-1], ("avax",))
        elif net == "solana": return "form" if len(raw(a)) == 32 else None
        elif net in ("sui", "aptos", "starknet", "movement"): return "form" if re.fullmatch(r"0x[0-9a-fA-F]{1,64}", a) and len(a) > 50 else None
        elif net == "near": return "form" if re.fullmatch(r"[0-9a-f]{64}|(?=.{2,64}$)[a-z0-9]+([-_.][a-z0-9]+)*", a) else None
        elif net == "filecoin":
            if a[:2] == "0x": return evm(a)
            if a[1] in "13": b = base64.b32decode(a[2:].upper() + "=" * (-len(a[2:]) % 8)); ok = hashlib.blake2b(bytes([int(a[1])]) + b[:-4], digest_size=4).digest() == b[-4:]
            else: return "form" if re.fullmatch(r"f[024][0-9a-z]+", a) else None
        elif net == "ontology": ok = c58(a, (23,))
        elif net == "hedera": return "form" if re.fullmatch(r"0\.0\.\d{1,10}", a) else None
        elif net == "eos": return "form" if re.fullmatch(r"[a-z1-5.]{1,12}", a) else None
        elif net == "monero": return ("digits" if xmr(a) else None)
        return "digits" if ok else None
    except (ValueError, binascii.Error, IndexError): return None
def xmr(a):
    if len(a) not in (95, 106): return False
    S = {0: 0, 2: 1, 3: 2, 5: 3, 6: 4, 7: 5, 9: 6, 10: 7, 11: 8}; o = b""
    for i in range(0, len(a), 11):
        s = a[i:i + 11]; n = 0
        for c in s: n = n * 58 + B58.index(c)
        if n >> 8 * S[len(s)]: return False
        o += n.to_bytes(S[len(s)], "big")
    return bytes.fromhex(keccak(o[:-4]))[:4] == o[-4:]
def guess(a):
    """network by the address's own form, for papers that do not name the network"""
    for n in ("bitcoin", "ethereum", "tron", "litecoin", "xrp", "dogecoin", "stellar", "monero"):
        if check(n, a): return n
AD = re.compile(r"(?<![0-9A-Za-z])(0x[0-9a-fA-F]{40}|bc1[02-9ac-hj-np-z]{39,59}|ltc1[02-9ac-hj-np-z]{39,59}|T[1-9A-HJ-NP-Za-km-z]{33}|[13][1-9A-HJ-NP-Za-km-z]{25,33}|[LMD][1-9A-HJ-NP-Za-km-z]{33}|r[1-9A-HJ-NP-Za-km-z]{24,34}|G[A-Z2-7]{55}|[48][1-9A-HJ-NP-Za-km-z]{94})(?![0-9A-Za-z])")
HOSTS = re.compile(r"(?i)(^|\.)(stellarmint\.io|xmint\.io|sl8\.online|nip\.io|xlmeme\.com|overlumens\.com|mintx\.co|quest\.stellar\.org|firstledger\.net|workers\.dev|pages\.dev|vercel\.app|netlify\.app|github\.io|web\.app|firebaseapp\.com|onrender\.com|herokuapp\.com|surge\.sh|glitch\.me|repl\.co|replit\.app|replit\.dev|wixsite\.com|wordpress\.com|blogspot\.com|webflow\.io|framer\.(app|website)|fly\.dev|up\.railway\.app|amazonaws\.com|cloudfront\.net|r2\.dev|carrd\.co|lovable\.app|bolt\.host|ngrok\S*|xrp\.cafe|000webhostapp\.com|my\.canva\.site|godaddysites\.com|square\.site|weebly\.com|gitlab\.io|bitbucket\.io|stackblitz\.io)$")
def reg(d): p = d.lower().split("."); return ".".join(p[-3:] if len(p) > 2 and p[-2] in ("co", "com", "org", "net", "gov", "ac") else p[-2:])
def crowded(sites, most=3):
    """website owners that lend many of their own sub-sites to different accounts: coin-making services, which name nobody"""
    import collections; C = collections.defaultdict(set)
    for d in sites: C[reg(d)].add(d)
    return {r for r, v in C.items() if len(v) >= most}

def grab(u, binary=False, data=None):
    c = ["curl", "-sSLf", "--retry", "3", "--max-time", "300", "-A", UA, u] + (["-H", "content-type: application/json", "-d", data] if data else []); r = subprocess.run(c, capture_output=True); b = r.stdout if not r.returncode else b""
    return b if binary else b.decode("utf8", "replace")
def keep(pairs):   # an address that fails its own network's check digits is dropped; the network is remembered for published.py
    out = []
    for n, a in pairs:
        if n and check(n, a):
            k = a.lower() if re.match(r"(?i)0x|bc1|ltc1", a) else a; NETS[k] = "ETH" if n in EVM else CODE.get(n, n.upper()); NETS.setdefault(a, NETS[k]); out.append(a)
    return out
def ripemd(b):   # some machines ship without it
    try: return hashlib.new("ripemd160", b).digest()
    except ValueError: pass
    r1 = [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,7,4,13,1,10,6,15,3,12,0,9,5,2,14,11,8,3,10,14,4,9,15,8,1,2,7,0,6,13,11,5,12,1,9,11,10,0,8,12,4,13,3,7,15,14,5,6,2,4,0,5,9,7,12,2,10,14,1,3,8,11,6,15,13]
    r2 = [5,14,7,0,9,2,11,4,13,6,15,8,1,10,3,12,6,11,3,7,0,13,5,10,14,15,8,12,4,9,1,2,15,5,1,3,7,14,6,9,11,8,12,2,10,0,4,13,8,6,4,1,3,11,15,0,5,12,2,13,9,7,10,14,12,15,10,4,1,5,8,7,6,2,13,14,0,3,9,11]
    s1 = [11,14,15,12,5,8,7,9,11,13,14,15,6,7,9,8,7,6,8,13,11,9,7,15,7,12,15,9,11,7,13,12,11,13,6,7,14,9,13,15,14,8,13,6,5,12,7,5,11,12,14,15,14,15,9,8,9,14,5,6,8,6,5,12,9,15,5,11,6,8,13,12,5,12,13,14,11,8,5,6]
    s2 = [8,9,9,11,13,15,15,5,7,7,8,11,14,14,12,6,9,13,15,7,12,8,9,11,7,7,12,7,6,15,13,11,9,7,15,11,8,6,6,14,12,13,5,14,13,13,7,5,15,5,8,11,14,14,6,14,6,9,12,9,12,5,15,8,8,5,12,9,12,5,14,6,8,13,6,5,15,13,11,11]
    K1, K2 = (0, 0x5A827999, 0x6ED9EBA1, 0x8F1BBCDC, 0xA953FD4E), (0x50A28BE6, 0x5C4DD124, 0x6D703EF3, 0x7A6D76E9, 0); M = 0xffffffff; rol = lambda x, n: (x << n | x >> 32 - n) & M
    F = [lambda x, y, z: x ^ y ^ z, lambda x, y, z: x & y | ~x & z & M, lambda x, y, z: (x | ~y & M) ^ z, lambda x, y, z: x & z | y & ~z & M, lambda x, y, z: x ^ (y | ~z & M)]
    h = [0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0]; m = b + b"\x80" + b"\0" * (-(len(b) + 9) % 64) + (len(b) * 8).to_bytes(8, "little")
    for o in range(0, len(m), 64):
        X = [int.from_bytes(m[o + 4 * i:o + 4 * i + 4], "little") for i in range(16)]; V = []
        for r, s, K, f in ((r1, s1, K1, F), (r2, s2, K2, F[::-1])):
            a, b_, c, d, e = h
            for j in range(80): t = (rol((a + f[j // 16](b_, c, d) + X[r[j]] + K[j // 16]) & M, s[j]) + e) & M; a, e, d, c, b_ = e, d, rol(c, 10), b_, t
            V.append((a, b_, c, d, e))
        (a, b_, c, d, e), (p, q, r_, s_, t_) = V; h = [(h[1] + c + s_) & M, (h[2] + d + t_) & M, (h[3] + e + p) & M, (h[4] + a + q) & M, (h[0] + b_ + r_) & M]
    return b"".join(x.to_bytes(4, "little") for x in h)
def b58c(v, h):
    b = bytes([v]) + h; b += sha(sha(b))[:4]; n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s
def seg(ver, prog):
    d, acc, bits = [ver], 0, 0
    for x in prog:
        acc = acc << 8 | x; bits += 8
        while bits >= 5: bits -= 5; d.append(acc >> bits & 31)
    if bits: d.append(acc << 5 - bits & 31)
    def pm(v):
        k = 1
        for x in v:
            t = k >> 25; k = (k & 0x1ffffff) << 5 ^ x
            for i, g in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)): k ^= g if t >> i & 1 else 0
        return k
    c = pm([3, 3, 0, 2, 3] + d + [0] * 6) ^ (1 if ver == 0 else 0x2bc830a3); return "bc1" + "".join(B32[x] for x in d + [c >> 5 * (5 - i) & 31 for i in range(6)])
def owners(h):
    """the address behind every input that carries a signature, and whether every input has one"""
    f = io.BytesIO(bytes.fromhex(h)); rd = lambda n: int.from_bytes(f.read(n), "little")
    def vi():
        n = rd(1); return n if n < 253 else rd({253: 2, 254: 4, 255: 8}[n])
    f.read(4); assert f.read(2) == b"\0\1"; I = []
    for _ in range(vi()): tx = f.read(32)[::-1].hex(); v = rd(4); s = f.read(vi()); f.read(4); I.append((tx, v, s))
    for _ in range(vi()): f.read(8); f.read(vi())
    out = []
    for tx, v, s in I:
        W = [f.read(vi()) for _ in range(vi())]
        if not any(len(w) > 60 and w[0] == 0x30 for w in W): continue            # no signature: proves nothing
        prog = sha(W[-1]) if len(W[-1]) != 33 or len(W) != 2 else ripemd(sha(W[-1])); r = b"\0" + bytes([len(prog)]) + prog
        if s: assert s[1:] == r, "script and signature do not fit"; out.append((b58c(5, ripemd(sha(r))), tx, v))
        else: out.append((seg(0, prog), tx, v))
    return out, len(I)

txt = lambda b: b.decode("utf8", "ignore")
def backpack(b):   # its open interface: one line a wallet
    N = {"Bsc": "bnb", "BitcoinCash": "bitcoin-cash", "Eclipse": "solana", "Sei": "sei-evm", "Fogo": "solana"}
    return keep((("sei" if x["blockchain"] == "Sei" and x["address"][:2] != "0x" else N.get(x["blockchain"], x["blockchain"].lower())), x["address"]) for x in json.loads(b or b"[]"))
def wbtc(b): return keep(("bitcoin", x["address"]) for x in json.loads(b)["data"]["reserves"]["addresses"]) if b else []
def cb(b): return keep(({"ripple": "xrp"}.get(x["balance"]["network"]["name"], x["balance"]["network"]["name"]), x["address"]) for x in json.loads(b).get("reserveAddresses", [])) if b else []
def block(b):   # a signed bitcoin transaction over every coin it holds: the address is worked out from the script that signed
    out = []
    for u in sorted(set(re.findall(r"/proof-of-reserves/proofs/[^\"\\ ]+\.zip", txt(b)))):
        z = zipfile.ZipFile(io.BytesIO(grab("https://block.xyz" + u, True)))
        for n in z.namelist():
            for t in json.loads(z.read(n))["transactions"]: out += [("bitcoin", a) for a, _, _ in owners(t["signed_transaction_hex"])[0]]
    return keep(out)
def htx(b):
    out, H = [], None
    for r in csv.reader(io.StringIO(txt(b))):
        low = [c.strip().lower() for c in r]
        if "address" in low: H = low.index("address"); continue
        if H is None or len(r) < 3: continue
        c, a = r[0], r[H].strip(); out.append(("tron" if a[0] == "T" else "ethereum" if a[:2] == "0x" else "solana" if "SOL" in c else {"BTC": "bitcoin", "DOGE": "dogecoin", "XRP": "xrp", "LTC": "litecoin", "BCH": "bitcoin-cash"}.get(c), a))
    return keep(out)
F = [("btc ", "bitcoin"), ("eth/", "ethereum"), ("polygon", "polygon"), ("avalanche hot", "avalanche-x"), ("avalanche", "avalanche"), ("cardano", "cardano"), ("algorand", "algorand"), ("aptos", "aptos"), ("bitcoin cash", "bitcoin-cash"), ("bitcoin sv", "bitcoin-sv"), ("cosmos", "cosmos"), ("dash", "dash"), ("elrond", "elrond"), ("eos", "eos"), ("ethereum classic", "ethereum-classic"),
     ("fantom", "fantom"), ("filecoin", "filecoin"), ("kusama", "kusama"), ("litecoin", "litecoin"), ("luna", "terra-classic"), ("near", "near"), ("omni", "bitcoin"), ("polkadot", "polkadot"), ("ripple", "xrp"), ("solana", "solana"), ("stellar", "stellar"), ("sui", "sui"), ("tezos", "tezos"), ("ton", "ton"), ("tron", "tron"), ("zcash", "zcash"), ("doge", "dogecoin"), ("optimism", "optimism"), ("arbitrum", "arbitrum"),
     ("planets", "algorand"), ("atlas", "solana"), ("stepn", "solana"), ("green satoshi", "solana"), ("polis", "solana"), ("monero", "monero"), ("celestia", "celestia"), ("sei", "sei"), ("hedera", "hedera"), ("xrp", "xrp"), ("trx", "tron"), ("callisto", "callisto"), ("base", "base"), ("bnb", "bnb"), ("bsc", "bnb")]
def bitfinex(b):
    out = []
    for l in txt(b).split("\n"):
        a, _, w = l.partition(" - "); a, w = a.strip().split(" ")[0], w.strip().lower(); n = next((v for k, v in F if w.startswith(k)), None)
        if a: out.append((n, a.lower() if n in ("elrond", "terra-classic") else a))
    return keep(out)
def swissborg(b):
    S = {"ripple": "xrp", "bitcoin-segwit": "bitcoin", "bitcoin-legacy": "bitcoin", "hederahashgraph": "hedera", "doge": "dogecoin", "cosmoshub": "cosmos", "telegram": "ton"}
    return keep((S.get(r["Address type"].lower(), r["Address type"].lower()), r["address"].strip()) for r in csv.DictReader(io.StringIO(txt(b))))
def cexio(b):   # the page names the coin just before its address
    N = {"bch": "bitcoin-cash", "btc": "bitcoin", "bitcoin": "bitcoin", "eth": "ethereum", "ethereum": "ethereum", "trx": "tron", "tron": "tron", "ltc": "litecoin", "litecoin": "litecoin", "doge": "dogecoin", "xrp": "xrp", "sol": "solana", "solana": "solana"}; out, last = [], ""
    s = re.sub(r"<[^>]+>", "\n", html.unescape(re.sub(r"<(script|style)[\s\S]*?</\1>", " ", txt(b))))
    for w in re.findall(r"[A-Za-z0-9:]{25,}|\b[A-Za-z]{3,8}\b", s):
        if w.lower() in N: last = N[w.lower()]
        elif len(w) >= 25: g = guess(w); out.append(("bitcoin-cash" if last == "bitcoin-cash" and check("bitcoin-cash", w) else g or ("solana" if last == "solana" else None), w))
    return keep(out)
def lists():
    g = "https://raw.githubusercontent.com/"
    return [("block", "https://block.xyz/proof-of-reserves", block, today), ("backpack", "https://api.backpack.exchange/api/v1/wallets", backpack, today), ("wbtc", "https://openapi.wbtc.network/public/v1/proof-of-reserve", wbtc, today), ("htx", g + "huobiapi/Tool-Node.js-VerifyAddress/main/snapshot/huobi_por.csv", htx, today), ("bitfinex", g + "bitfinexcom/pub/main/wallets.txt", bitfinex, today),
            ("swissborg", g + "SwissBorg/pub/main/swissborg-wallets.csv", swissborg, today), ("cex-io", "https://blog.cex.io/wallet-address-list", cexio, today)] + [("coinbase", f"https://www.coinbase.com/cb{c}/proof-of-reserves.json", cb, today) for c in ("btc", "ltc", "xrp", "doge", "ada", "hype")]
NAMES = {"block": ("Block, Inc. (Cash App and Square)", "company"), "backpack": ("Backpack Exchange", "exchange"), "wbtc": ("Wrapped Bitcoin reserve (custodians BitGo and BiT Global)", "custodian"), "htx": ("HTX (formerly Huobi)", "exchange"), "bitfinex": ("Bitfinex", "exchange"), "swissborg": ("SwissBorg", "exchange"), "cex-io": ("CEX.IO", "exchange"), "coinbase": ("Coinbase", "exchange")}
def tom(b):
    try: return tomllib.loads(txt(b).lstrip("\ufeff").replace("\r\n", "\n"))
    except Exception: return {}
def said(net):   # the accounts a website's own file lists as its own
    def f(b, ledger=None):
        t = tom(b); L = [x for k, v in t.items() if k.upper()[:7] in ("ACCOUNT", "TOKENS", "TOKEN", "CURRENC", "CURRENCI") for x in (v if isinstance(v, list) else [v])]
        A = {x if isinstance(x, str) else x.get("address") or x.get("issuer") for x in L if isinstance(x, (str, dict))}; return keep((net, a) for a in A if isinstance(a, str) and (ledger is None or a in ledger))
    return f
def sites(least=(100, 300)):
    """(website, link to its file, function, date): only accounts that name that website on the ledger AND stand in the website's file. About 45 minutes: it reads both ledgers' whole coin lists, slowly."""
    out = []; L, o = {}, 0
    while o < 6000:   # XRP Ledger: the coin list is only a list of accounts to ask about
        d = json.loads(grab(f"https://s1.xrplmeta.org/tokens?limit=100&offset={o}&sort_by=trustlines&include_changes=false") or '{"tokens":[]}')["tokens"]; o += 100; time.sleep(.3)
        for x in d: L[x["issuer"]] = 1
        if not d or int(d[-1]["metrics"].get("trustlines") or 0) < least[0]: break
    def dom(a):
        try: return a, re.sub(r"^https?://", "", bytes.fromhex(json.loads(grab("https://xrplcluster.com", data=json.dumps({"method": "account_info", "params": [{"account": a, "ledger_index": "validated"}]})))["result"]["account_data"].get("Domain", "")).decode("utf8", "replace").strip().lower()).split("/")[0]
        except (KeyError, ValueError): return a, ""
    X = collections.defaultdict(set)
    with ThreadPoolExecutor(4) as ex:
        for a, d in ex.map(dom, L): X[d].add(a)
    S = collections.defaultdict(set); u = "https://horizon.stellar.org/assets?limit=200&order=asc"
    while u:   # Stellar: the ledger itself gives each coin's website file
        d = json.loads(grab(u) or "{}"); R = d.get("_embedded", {}).get("records", []); u = d["_links"]["next"]["href"] if R else None; time.sleep(.35)
        for x in R:
            if x["_links"]["toml"]["href"] and sum(x.get("accounts", {}).values()) >= least[1]: S[urllib.parse.urlparse(x["_links"]["toml"]["href"]).hostname].add(x["asset_issuer"])
    for D, net, f in ((X, "xrp", "/.well-known/xrp-ledger.toml"), (S, "stellar", "/.well-known/stellar.toml")):
        ok = {d for d in D if d and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", d) and not HOSTS.search(d)}
        with ThreadPoolExecutor(6) as ex: got = [(d, said(net)(b, D[d])) for d, b in ex.map(lambda d: (d, grab(f"https://{d}{f}", True)), sorted(ok))]
        good_ = {d for d, a in got if a}; crowd = crowded(good_); out += [(d, f"https://{d}{f}", (lambda b, l=D[d], n=net: said(n)(b, l)), today) for d in sorted(good_) if reg(d) not in crowd]
    return out
if __name__ == "__main__":
    for who, u, read, day in sites() if "sites" in sys.argv else lists(): a = read(grab(u, True)); print(who, day, "addresses", len(set(a)), dict(collections.Counter(NETS[x] for x in set(a)).most_common(5)), flush=True)
