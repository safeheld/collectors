"""New gambling websites, the day they appear. A website needs a security certificate before it can open, and every certificate is written to public logs that anyone may read. This reads the names in one of the largest
logs (Let's Encrypt, the small "names" files the log publishes for watchers), keeps those that speak of gambling, and says which copy the name of a site a government already blocks and which speak of Britain.
Left out: sites the British Gambling Commission licenses, sites already on a government's list. Prints counts only.
Output: src/watchlists/new_sites/<day>.json.gz {address: [marks, brand]} (b: carries the name of a blocked site, g: speaks of Britain, s: a plain gambling word) and state.json (how far the log has been read).
Usage: new_gambling_sites.py [files to read at most]      test: OUT=<folder> BLOCKED=<folder of the blocked lists> UKGC=<file> new_gambling_sites.py 2000"""
import collections, concurrent.futures as cf, gzip, json, os, re, sys, time, urllib.request
OUT = os.environ.get("OUT"); H = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com", "Accept-Encoding": "gzip"}; AGAIN = "again" in sys.argv; MOST = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 160_000; st = collections.Counter(); T0 = time.time()
if not OUT:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
def load(p, env):
    b = open(f"{os.environ[env]}/{p.split('/')[-1]}" if env == "BLOCKED" else os.environ[env], "rb").read() if os.environ.get(env) else store.get("src/watchlists/" + p); return json.loads(gzip.decompress(b)) if b else {}
def get(u):
    for t in range(5):
        try: b = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40).read(); return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except Exception: time.sleep(3 * (t + 1))
    st["files not read"] += 1; return b""
def path(i):
    s = f"{i % 1000:03d}"; i //= 1000
    while i: s = f"x{i % 1000:03d}/" + s; i //= 1000
    return s
def label(d): p = d.split("."); return p[-3] if len(p) > 2 and len(p[-1]) == 2 and p[-2] in ("co", "com", "net", "org", "me", "gen", "ltd", "plc", "gov", "ac") else p[-2] if len(p) > 1 else p[0]
def root(d): p = d.split("."); return ".".join(p[-3:] if len(p) > 2 and len(p[-1]) == 2 and p[-2] in ("co", "com", "net", "org", "me", "gen", "ltd", "plc", "gov", "ac") else p[-2:])
stem = lambda d: re.sub(r"[^a-z]", "", label(d))   # vavada-07.ru, vavada168.com: the same name under new numbers
held = {}; n = collections.Counter()
for i in range(256): held.update(dict.fromkeys(load(f"blocked/{i:02x}.json.gz", "BLOCKED")))
for d in held: n[stem(d)] += 1
WORD = re.compile(r"casino|kasino|cazino|gamstop|betting|roulette|poker|bingo|sportsbook|bookmaker|jackpot|sweepstake|freespin|slots(?!$)|slots?\d|^slot|\bbet\b|bet\d{2,}|\d{1,3}x?bet|bet$|^bet|gambl|wager")
SKIP = {"casino", "casinos", "bet", "betting", "poker", "slots", "slot", "bingo", "online", "game", "games", "play", "club", "sport", "sports", "live", "best", "gold", "star", "royal", "lucky", "king", "win", "winner", "magic", "vegas"}
PLAIN = re.compile(r"asino|azino|bet|poker|slot|bingo|gamb|gamstop|roulette|jackpot|sportsbook|bookmaker|sweepstake|freespin|wager"); W0 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph", "common_words.json"))); COMMON = {str(x).lower() for k in ("w", "place") for x in W0[k]} | SKIP
BRAND = {s for s, k in n.items() if k >= 8 and len(s) >= 5 and s not in SKIP}; OWN = {s for s in BRAND if not PLAIN.search(s) and s not in COMMON and s.rstrip("s") not in COMMON}   # an ordinary word (planet, sierra) says nothing on its own: it counts only beside a gambling word
OF_ITS_OWN = lambda x: len(re.sub(r"online|casinos?|kasino|slots?|betting|bets?|poker|bingo|jackpot|roulette|gambling|sports?|lottery|bonus|play|club|win", "", x)) >= 4   # a name that is only a colour and "casino" copies nobody
OWN2 = {s for s in BRAND if not PLAIN.search(s) and s not in SKIP}; BR = re.compile("|".join(sorted(map(re.escape, {x for x in BRAND if OF_ITS_OWN(x) and not re.fullmatch(r"(online|new|top|best|play|safe|live|win|my|the|royal|all)*(casino|kasino|slot|bet|poker|bingo|jackpot|roulette|betting|gambling|sportsbetting|lottery|bonus)s?", x)}), key=len, reverse=True)))
UK = load("ukgc_sites.json.gz", "UKGC").get("sites") or {}; GB = re.compile(r"\.uk$|(^|[^a-z])(uk|gb)([^a-z]|$)|uk\d*\.|british|britain|london|gamstop"); BETWORD = re.compile(r"alphabet|better|between|betty|elizabet|tibet|betreu|betrieb|beton|betterment|abet|sorbet|diabet|betancourt")
NAME = re.compile(rb'"DNS":\[([^\]]*)\]'); LIT = [x.encode() for x in ("asino", "azino", "bet", "poker", "slot", "bingo", "gambl", "gamstop", "roulette", "jackpot", "sportsbook", "bookmaker", "sweepstake", "freespin", "wager", *sorted(OWN2))]
def copy(s):   # a blocked site's name under a new number: vavada-07, vodka-t0u, interbahis185. An ordinary word must carry a figure as well
    m = re.match(r"([a-z]+)(\d{1,6}|-[a-z0-9]{1,4}|)$", s); return bool(m) and m[1] in OWN2 and (bool(re.search(r"\d", m[2])) or m[1] in OWN)
def lines(t):   # only the lines that hold one of the words: finding a word in the whole file is far quicker than looking at every line
    at = set()
    for x in LIT:
        p = t.find(x)
        while p >= 0: at.add(t.rfind(b"\n", 0, p) + 1); q = t.find(b"\n", p); p = t.find(x, q) if q >= 0 else -1
    for i in at: q = t.find(b"\n", i); yield t[i:q if q >= 0 else None]
print("sites already on government lists", len(held), "names copied by eight or more of them", len(BRAND), "of them unlike any ordinary word", len(OWN), "licensed in Britain", len(UK), flush=True)
now = time.gmtime(); half = f"{now.tm_year + (now.tm_mon >= 10)}h{1 if now.tm_mon >= 10 or now.tm_mon < 4 else 2}"; B = f"https://mon.sycamore.ct.letsencrypt.org/{half}"   # certificates last ninety days: the log is the one for the half-year in which today's run out
size = int(get(B + "/checkpoint").split(b"\n")[1]); state = {} if OUT or AGAIN else json.loads(store.get("src/watchlists/new_sites/state.json") or b"{}"); end = size // 256; start = max(end - MOST, state.get("next", 0) if state.get("log") == B else 0); found = {}
def one(i): return get(f"{B}/tile/names/{path(i)}")
with cf.ThreadPoolExecutor(24) as P:
    for a in range(start, end, 2000):
        for t in P.map(one, range(a, min(end, a + 2000))):
            st["certificates"] += t.count(b"\n")
            for l in lines(t):
                for m in NAME.finditer(l):
                    for d in {root(x.strip().strip('"').lstrip("*.").lower()) for x in m[1].decode("ascii", "replace").split(",")}:
                        if d in found or d in held or d in UK or "." not in d: continue
                        s = label(d); b = BR.match(re.sub(r"[^a-z]", "", re.sub(r"^(www|get|my|the|play|go|new|official)-?", "", s))); w = WORD.search(s)
                        if not b and not w or w and not b and re.fullmatch(r"bet|bet$|\^bet", w[0]) and BETWORD.search(s): continue
                        if b and not w and not copy(s): continue
                        found[d] = (("b" if b else "") + ("g" if GB.search(d) else "") + ("s" if w else ""), b[0] if b else None)
        if (a - start) % 20000 == 0: print("files", a - start, "of", end - start, "certificates", st["certificates"], "sites", len(found), round(time.time() - T0), "s", flush=True)
c = collections.Counter(x for v in found.values() for x in v[0]); print({**st, "new gambling-like sites": len(found), "carry the name of a blocked site": c["b"], "speak of Britain": c["g"], "a plain gambling word": c["s"], "seconds": round(time.time() - T0)})
if st["certificates"] < 100_000 or st["files not read"] > (end - start) * .02: raise SystemExit("too little of the log was read: nothing written")
day = time.strftime("%Y-%m-%d", now); f = f"src/watchlists/new_sites/{day}.json.gz"
if OUT: os.makedirs(OUT, exist_ok=True); open(f"{OUT}/{day}.json.gz", "wb").write(gzip.compress(json.dumps(found, separators=(",", ":")).encode()))
else:
    old = None if AGAIN else store.get(f); found = {**(json.loads(gzip.decompress(old)) if old else {}), **found}
    store.put(f, gzip.compress(json.dumps(found, separators=(",", ":")).encode(), 9)); store.put("src/watchlists/new_sites/state.json", json.dumps({"log": B, "next": end, "read": day}).encode())
