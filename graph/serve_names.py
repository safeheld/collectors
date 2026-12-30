"""Second pass over the serving files: every link gets the card of its other end, so that a company and the names of its neighbours come in one read.
A link line kept in the piece of one bucket (the first four hex characters of a record's permanent ID) gets "fc" (the card of its "from" end) or "tc" (of its "to" end)
for each end that lives in another bucket: [name, kind, country, birth month, nationality], exactly what that record's line in the cards piece holds.
The service reads the names from the links and opens a cards piece only for an end without one. A pack this pass has not reached stays valid as it is.
Usage: serve_names.py <job> <jobs>   (VER = the version, as for serve.py; run after every part of serve.py has finished, since the cards of all parts are read)"""
import gzip, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from pack import pack, places, unpack
VER = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]; assert re.match(r"\d+$", VER); ROOT = f"src/serve/pack/{VER}"; JOB, JOBS = int(sys.argv[1]), int(sys.argv[2])
KEYS = [f"{k:02x}" for k in range(256)]; MINE = list(range(JOB, NS, JOBS)); END = re.compile(r'"(from|to)":"((?:co|pe)_[0-9a-f]{16})"')
have = {k for k, _ in store.ls(f"{ROOT}/")}   # only what is there is asked for
def pieces(o):   # every piece of one pack, as text
    b = store.get(o) if o in have else None
    if not b: return
    for k in KEYS:
        z = unpack(b, k)
        if z: yield k, gzip.decompress(z).decode()
done = with_card = bare = saved = 0; fails = []; WHERE = []
def one_line(line, me):
    global with_card, bare
    if not line or '"fc":' in line or '"tc":' in line or not line.endswith("}"): return line   # already done by an earlier run of this pass
    add = ""
    for m in END.finditer(line):
        e = m.group(2)
        if e[3:7] == me: continue
        c = cards.get(e)
        if c: add += f',"{"fc" if m.group(1) == "from" else "tc"}":{c}'; with_card += 1
        else: bare += 1
    return line[:-1] + add + "}" if add else line
for PART in (MINE[::2], MINE[1::2]):   # in two halves: with 60 million other ends one part of the twelfth version filled its machine and was stopped
    want, cards = set(), {}; n = 0
    for i in PART:   # which other ends this part's links name
        for k, t in pieces(f"{ROOT}/links4/{i:02x}"):
            me = f"{i:02x}{k}"
            for m in END.finditer(t):
                if m.group(2)[3:7] != me: want.add(m.group(2))
            n += t.count("\n")
    print("link lines", n, "other ends wanted", len(want), flush=True)
    cards = {}
    def read_cards(j):
        out = {}
        for k, t in pieces(f"{ROOT}/cards/{j:02x}"):
            for line in t.split("\n"):
                q = line[:19]
                if q in want:
                    f = line.split("\t"); out[q] = json.dumps((f[1:6] + [""] * 5)[:5], ensure_ascii=False, separators=(",", ":"))
        return out
    with ThreadPoolExecutor(6) as ex:
        for j, c in enumerate(ex.map(read_cards, range(NS))):
            cards.update(c)
            if j % 64 == 63: print("cards packs read", j + 1, "cards kept", len(cards), flush=True)
    for i in PART:
        P = {}
        for k, t in pieces(f"{ROOT}/links4/{i:02x}"):
            me = f"{i:02x}{k}"; L = [one_line(x, me) for x in t.split("\n") if x]; done += len(L); P[k] = gzip.compress(("\n".join(L) + "\n").encode(), 6)
        if not P: continue
        try: store.put(f"{ROOT}/links4/{i:02x}", pack(P)); saved += 1; WHERE.extend((int(f"{i:02x}{k}", 16), *x) for k, x in places(P).items())
        except BaseException as e: fails.append(i); print("upload failed", i, type(e).__name__, str(e)[:100], flush=True)
print("link lines", done, "cards put on", with_card, "ends with no card", bare, "packs saved", saved, "failed", len(fails), flush=True)
if fails: raise SystemExit(f"{len(fails)} packs failed to upload")
import struct
store.put(f"{ROOT}/where.l.{JOB}", b"".join(struct.pack("<HII", *x) for x in sorted(WHERE)))   # this pass writes the links packs last, so only it knows where their pieces are
store.put(f"{ROOT}/cards-on-links.{JOB}.json", json.dumps({"lines": done, "cards_on": with_card, "no_card": bare, "packs": saved, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
