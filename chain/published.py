"""Addresses an exchange publishes and signs as its own (proof of reserves). First-hand, with a date, so it needs no labelling service.
Also tests Buckingham's own naming rule against it: of the accounts the exchange says are its own, how many did the rule name, and how many did it give to somebody else?"""
import collections, csv, gzip, hashlib, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
OKX = "https://static.okx.com/cdn/okx/por/chain/por_csv_"; FILES = [("okx", OKX + f + ".zip", d) for f, d in (("2026120300_V2", "2026-12-03"), ("2026110100_V1", "2026-11-01"), ("2026100300_V4", "2026-10-03"), ("2026090800_V1", "2026-09-08"), ("2026081100_V6", "2026-08-11"), ("2026070700_V3", "2026-07-07"), ("2026061900_V3", "2026-06-19"))]
key = lambda a: a.lower() if re.match(r"(?i)0x|bc1|ltc1", a) else a
A, C, used = {}, collections.Counter(), []
for who, u, day in FILES:
    r = subprocess.run(["curl", "-sSLf", "--retry", "3", "--max-time", "900", "-A", UA, "-o", "/tmp/o.zip", u], capture_output=True)
    if r.returncode or not zipfile.is_zipfile("/tmp/o.zip"): print("not available", day, flush=True); continue
    z = zipfile.ZipFile("/tmp/o.zip"); n = new = 0
    for i in z.infolist():
        if not i.filename.endswith(".csv"): continue
        H = None
        for row in csv.reader(io.TextIOWrapper(z.open(i), encoding="utf8", errors="replace")):
            low = [c.strip().lower() for c in row]
            if "address" in low: H = low; continue
            if not H or len(row) < len(H) - 2: continue
            d = dict(zip(H, row)); a = key((d.get("address") or "").strip()); net = (d.get("network") or "").strip()
            if len(a) < 20 or len(a) > 90: continue
            n += 1; x = A.setdefault((who, a), {"net": set(), "last": day, "first": day})
            if len(x["net"]) == 0: new += 1
            x["net"].add(net); x["first"] = min(x["first"], day); x["last"] = max(x["last"], day)
    used.append(day); print(who, day, "rows", n, "new addresses", new, flush=True)
# Exchanges that publish shorter lists: their own page, feed, file or audited report. An address is read by its form, and a Tron or old-style Bitcoin address must pass its own checksum.
AL = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def good(a):
    if re.fullmatch(r"0x[0-9a-fA-F]{40}", a): return "ETH"
    if re.fullmatch(r"bc1[02-9ac-hj-np-z]{39,59}", a): return "BTC"
    if not re.fullmatch(r"[T13][1-9A-HJ-NP-Za-km-z]{25,33}", a): return None
    n = 0
    for ch in a: n = n * 58 + AL.index(ch)
    b = n.to_bytes(25, "big") if n < 1 << 200 else b"\0" * 25
    return ("TRX" if a[0] == "T" else "BTC") if hashlib.sha256(hashlib.sha256(b[:21]).digest()).digest()[:4] == b[21:] else None
def get(u, f="/tmp/l"):
    r = subprocess.run(["curl", "-sSLf", "--retry", "3", "--max-time", "300", "-A", "Mozilla/5.0 (compatible; " + UA + ")", "-o", f, u], capture_output=True, text=True); return open(f, "rb").read() if not r.returncode else (print("not available", u.split("/")[2], r.stderr.strip()[-120:], flush=True), b"")[1]
def words(b): return re.findall(r"0x[0-9a-fA-F]{40}(?![0-9a-fA-F])|\bbc1[02-9ac-hj-np-z]{39,59}\b|\b[T13][1-9A-HJ-NP-Za-km-z]{25,33}\b", b.decode("utf8", "ignore"))
def pdf(b):
    if b[:4] != b"%PDF": return b""
    open("/tmp/r.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/r.pdf", "-"], capture_output=True).stdout
def feed(b):   # any field named address in the answer; never a token contract
    out = []
    def walk(o, k=""):
        if isinstance(o, dict): [walk(v, x) for x, v in o.items()]
        elif isinstance(o, list): [walk(v, k) for v in o]
        elif isinstance(o, str) and "address" in k.lower() and "contract" not in k.lower(): out.extend(words(o.encode()))
    try: walk(json.loads(b))
    except ValueError: pass
    return out
def sheet(b):   # the part of the file that lists addresses, with the exchange's signature
    out, at = [], None
    for r in csv.reader(io.StringIO(b.decode("utf8", "ignore"))):
        low = [c.strip().lower() for c in r]
        if "address" in low: at = low.index("address"); continue
        if at is not None and len(r) > at: out += words(r[at].encode())
    return out
today = time.strftime("%Y-%m-%d")
def lines(b):   # one address a line, then the coin; forks of Bitcoin that share its address form are left out
    out = []
    for l in b.decode("utf8", "ignore").split("\n"):
        a, _, w = l.partition(" - ")
        if re.search(r"(?i)\b(btc|bitcoin)\b(?! cash| sv| gold)|eth/erc20|tron|trc20|polygon|avalanche \(c", w): out += words(a.encode())
    return out
# Binance is not read here: its robots file closes /bapi/ to every reader (seen 27 December 2026); what was kept before stays as it was
LISTS = [("bitfinex", "https://raw.githubusercontent.com/bitfinexcom/pub/main/wallets.txt", lines, today), ("htx", "https://raw.githubusercontent.com/huobiapi/Tool-Node.js-VerifyAddress/main/snapshot/huobi_por.csv", sheet, today)]
def pages(_):   # Bitstamp's own transparency feed, a hundred lines a page. Coins that share Bitcoin's address form are left out
    out, seen = [], set()
    for p in range(1, 60):
        try: W = json.loads(get(f"https://www.bitstamp.net/api/v2/wallet_transparency/?per_page=100&page={p}"))["wallets"]
        except (ValueError, KeyError): break
        new = {(x["network"], x["address"]) for L in W.values() for x in L} - seen
        if not new: break
        seen |= new; out += [a for n, a in new if n in ("bitcoin", "ethereum", "trx", "arbitrum-one", "base", "bsc", "polygon", "op-mainnet", "avalanche-c-chain")]
    return out
def reserve(b): return [x["address"] for x in json.loads(b).get("reserveAddresses", [])] if b else []
def after(word): return lambda b: [a for a in words(b[b.find(word):]) if not a.startswith("0x")] if word in b else []
def evmbtc(b): return [a for l in b.decode("utf8", "ignore").splitlines() for a in words(l.encode()) if re.search(r"(?i),(evm|btc|bitcoin|tron|trx|ethereum),", l)]
LISTS += [("swissborg", "https://raw.githubusercontent.com/SwissBorg/pub/main/swissborg-wallets.csv", evmbtc, today), ("cex-io", "https://blog.cex.io/wallet-address-list", words, today),
          ("coinbase", "https://www.coinbase.com/cbbtc/proof-of-reserves.json", reserve, today), ("circle", "https://www.circle.com/cirbtc", after(b"BTC reserve addresses"), today)]
URLS = {"okx": "https://www.okx.com/proof-of-reserves"}
# Not read any more, seen 27 December 2026: Binance's robots file closes the feed; KuCoin's, Bitstamp's and Flipster's terms ask for a licence. What each published before stays with the day it was last seen
KEPT = ("binance", "kucoin", "bitstamp", "flipster"); old_ = collections.Counter()
for k in range(256):
    d = store.get(f"src/chain/published/{k:02x}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if not l: continue
        a, who, nets, f_, l_ = json.loads(l)
        if who in KEPT: A[(who, a)] = {"net": set(nets), "last": l_, "first": f_}; old_[who] += 1
print("kept from before", dict(old_), flush=True)
if not sum(old_.values()): raise SystemExit("the list as it stands could not be read: nothing written")
URLS.update({"binance": "https://www.binance.com/en/proof-of-reserves", "kucoin": "https://www.kucoin.com/blog/transparency-and-trust-a-detailed-list-of-kucoin-s-wallets-de", "bitstamp": "https://www.bitstamp.net/api/v2/wallet_transparency/", "flipster": "https://flipster.io/support/proof-of-reserves"})
import published_more as more; LISTS += more.lists(); plain = good; good = lambda a: more.NETS.get(a) or more.NETS.get(key(a)) or plain(a)
for who, u, read, day in LISTS:
    L = {(key(a), good(a)) for a in read(get(u))}; L = {x for x in L if x[1]}; new = 0
    for a, net in L:
        x = A.get((who, a))
        if x is None: x = A[(who, a)] = {"net": set(), "last": day, "first": day}; new += 1
        x["net"].add(net); x["first"] = min(x["first"], day); x["last"] = max(x["last"], day)
    print(who, day, "addresses", len(L), "new", new, dict(collections.Counter(n for _, n in L)), flush=True)
    if L: URLS.setdefault(who, u)
# Bybit's site does not serve files to machines: the addresses of its audited report of 1 December 2026 (Hacken) are kept beside this script, each passing its checksum
L = {(a, good(a)) for a in words(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bybit_2026-12-01.txt"), "rb").read())}; L = {x for x in L if x[1]}; URLS["bybit"] = "https://www.bybit.com/common-static/cht-static/por/Bybit_PoR_Audit_2026_Dec_1.pdf"
for a, net in L: A.setdefault(("bybit", a), {"net": {net}, "last": "2026-12-01", "first": "2026-12-01"})
print("bybit addresses", len(L), flush=True)
# Crypto.com's chief executive published its reserve addresses on 11 November 2022 (reported the same day by Finance Magnates)
for a in ("bc1qpy4jwethqenp4r7hqls660wy8287vw0my32lmy", "3LhhDLBVWBZChNQv8Dn4nDKFnCyojG1FqN", "3QsGsAXQ4rqRNvh5pEW55hf3F9PEyb7rVq", "bc1qr4dl5wa7kl8yu792dceg9z5knl2gkn220lk7a9", "bc1q4c8n5t00jmj8temxdgcc3t32nkg2wjwz24lywv", "14m3sd9HCCFJW4LymahJCKMabAxTK4DAqW",
          "0x72A53cDBBcc1b9efa39c834A540550e23463AAcB", "0x7758e507850da48cd47df1fb5f875c23e3340c50", "0xcffad3200574698b78f32232aa9d63eabd290703", "0x6262998Ced04146fA42253a5C0AF90CA02dfd2A3"):
    if good(a): A.setdefault(("crypto-com", key(a)), {"net": {good(a)}, "last": "2022-11-11", "first": "2022-11-11"})
URLS["crypto-com"] = "https://www.financemagnates.com/cryptocurrency/cryptocom-releases-cold-wallet-addresses-of-select-largest-assets/"
two = collections.Counter(a for _, a in A); shared = {a for a, n in two.items() if n > 1}
for k in [k for k in A if k[1] in shared]: del A[k]                      # claimed by two exchanges: a contract or a custodian, so it names neither
print("claimed by more than one exchange, left out", len(shared), flush=True)
S = collections.defaultdict(list)
for (who, a), x in A.items():
    for n in x["net"]: C[who, n] += 1
    S[hashlib.sha1(a.encode()).hexdigest()[:2]].append(json.dumps([a, who, sorted(x["net"])[:4], x["first"], x["last"]]))
print("addresses", len(A), "by network", C.most_common(20), flush=True)
for k, v in S.items(): store.put(f"src/chain/published/{k}.jl.gz", gzip.compress(("\n".join(sorted(v)) + "\n").encode()))
store.put("src/chain/published/meta.json", json.dumps({"addresses": len(A), "exchanges": URLS, "files": used, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
# the test: accounts OKX says are its own, against the name the payments rule gave them without seeing this list
own = {a[2:] for (w, a) in A if re.fullmatch(r"0x[0-9a-f]{40}", a)}; got = collections.Counter()
for k in range(256):
    d = store.get(f"src/chain/named/eth/{k:02x}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if l:
            r = json.loads(l)
            if r[0] in own: got[r[1], "confirmed" if r[2] == 1 else "probable"] += 1
print("Ethereum-style addresses published by OKX", len(own), "of which the payments rule had named", sum(got.values()), "as", dict(got), flush=True)
