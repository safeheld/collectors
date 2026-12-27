"""sear-v1: who sits on the board and who runs Swedish companies, from the yearly reports they file digitally with the Companies Registration Office (Bolagsverket). By law every board member and the chief executive sign the report, and the digital
form marks each signer's name and post. The Office gives the reports away as weekly files under the European Union's rules on high-value datasets: https://vardefulla-datamangder.bolagsverket.se/arsredovisningar-bulkfiler?prefix=arsredovisningar/
Kept: company number, each signer's name and post, and the day. Not kept: figures, auditors (counted only), reports of one-person businesses (their number is a personal number). The newest report says who is in post; somebody who signed only an
earlier one is kept as past. Prints counts only.   Usage: build_sear.py part <year> [first week] [last week] (reads the weekly files and saves the names found), then build_sear.py merge | build_sear.py test <a weekly zip file>
NOT YET RUN ON A REAL FILE (26 December 2026): the site turns this machine away. In a job, run `test` on one weekly file first: it lists every signature mark it met, so a different spelling shows at once."""
import collections, gzip, html, io, json, os, re, sys, urllib.parse, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); MARKS = collections.Counter(); BASE = "https://vardefulla-datamangder.bolagsverket.se/arsredovisningar-bulkfiler"; KEEP = "src/sear/"
TEXT = re.compile(r"<ix:nonNumeric\b([^>]*)>(.*?)</ix:nonNumeric>", re.S | re.I); ATT = lambda a, n: (re.search(rf"\b{n}\s*=\s*[\"']([^\"']*)", a, re.I) or [None, None])[1]; plain = lambda s: clean(html.unescape(re.sub(r"<[^>]+>", " ", s)))
def report(t, file):   # -> company number, last day of the year, day signed, [[name, post]]
    vals, people, order = collections.defaultdict(list), {}, []; last = {}
    for a, body in TEXT.findall(t):
        n = (ATT(a, "name") or "").split(":")[-1]; v = plain(body); m = re.search(r"(Tilltalsnamn|Fornamn|Efternamn|Foretradarroll|Roll|Titel)$", n)
        if re.search(r"nderskrift|nderteckn", n): MARKS[n] += 1
        if not m or "nderskrift" not in n: vals[n].append(v); continue
        base, part = n[:m.start()], {"Tilltalsnamn": "f", "Fornamn": "f", "Efternamn": "e"}.get(m.group(1), "r"); tup = ATT(a, "tupleRef")
        if tup: k = (base, tup)   # the marks of one signer share a group
        else:   # no group: a mark that is already filled begins the next signer
            i = last.get(base, 0); i += part in people.get((base, i), {}); last[base] = i; k = (base, i)
        if k not in people: people[k] = {}; order.append(k)
        people[k][part] = v
    num = re.sub(r"\D", "", (vals.get("Organisationsnummer") or [""])[0]); num = num[-10:] if len(num) in (10, 12) else (re.search(r"(\d{10})_", file) or ["", ""])[1]
    day = lambda *names: max((d for n, V in vals.items() if any(re.search(x, n) for x in names) for v in V for d in re.findall(r"20\d\d-\d\d-\d\d", v)), default=None)
    out = []
    for k in order:
        p = people[k]; who = clean(f"{p.get('f', '')} {p.get('e', '')}")
        if "evisor" in k[0]: st["auditors, left out"] += 1; continue
        if not p.get("e") or len(norm(who)) < 2 or re.search(r"\d", who): st["signature without a full name"] += 1; continue
        out.append([who, clean(p.get("r", ""))[:60]])
    return num, day(r"^RakenskapsarSistaDag"), day(r"^Undertecknande.*Datum", r"^UnderskriftHandling.*(Datum|Dag)"), out
def week(blob):
    z = zipfile.ZipFile(io.BytesIO(blob)); R = []
    for i in z.namelist():
        try: inner = zipfile.ZipFile(io.BytesIO(z.read(i))) if i.lower().endswith(".zip") else None
        except zipfile.BadZipFile: st["damaged report"] += 1; continue
        for f, rd in [(x, inner.read) for x in inner.namelist()] if inner else [(i, z.read)]:
            if not f.lower().endswith((".xhtml", ".html", ".xml")): continue
            t = rd(f).decode("utf-8", "replace"); st["reports"] += 1; num, end, signed, P = report(t, i)
            if len(num) != 10 or not end: st["no number or year"] += 1; continue
            if int(num[2]) < 2: st["one-person businesses, left out"] += 1; continue
            if not P: st["reports without a marked signer"] += 1; continue
            R.append([num, end, signed, P])
    return R
def listing(year):
    mark, K = "", []
    while True:
        x = curl(f"{BASE}?prefix={urllib.parse.quote(f'arsredovisningar/{year}/', safe='')}&marker={urllib.parse.quote(mark, safe='')}", 120).decode("utf-8", "replace")
        if "<ListBucketResult" not in x and "<Contents>" not in x: raise SystemExit("the list of weekly files did not open: nothing written: " + x[:120])
        k = re.findall(r"<Key>([^<]+)</Key>", x); K += k
        if "<IsTruncated>true" not in x or not k or k[-1] == mark: return sorted({q for q in K if q.endswith(".zip")})
        mark = k[-1]
if ARGS and ARGS[0] == "part":
    y = ARGS[1]; a, b = (int(ARGS[2]) if len(ARGS) > 2 else 0), (int(ARGS[3]) if len(ARGS) > 3 else 99); have = {k for k, _ in store.ls(KEEP)}
    for q in listing(y):
        w = int((re.search(r"/(\d+)_\d+\.zip$", q) or [0, 0])[1]); o = f"{KEEP}{y}-{q.rsplit('/', 1)[-1][:-4]}.jl.gz"
        if not a <= w <= b or o in have: continue
        curl(f"{BASE}/{urllib.parse.quote(q)}", 5400, "/tmp/sear.zip"); R = week(open("/tmp/sear.zip", "rb").read()); os.remove("/tmp/sear.zip"); store.put(o, gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in R).encode())); print(q, "companies with signers", len(R), dict(st), flush=True)
    raise SystemExit(0)
C = {}
def take(R):
    for num, end, signed, P in R: C.setdefault(num, {})[end] = max(C.get(num, {}).get(end, ("", [])), (signed or end, P), key=lambda x: x[0])
if TEST: take(week(open(ARGS[0], "rb").read())); print("signature marks met:", MARKS.most_common(40))
else:
    F = [k for k, _ in store.ls(KEEP) if k.endswith(".jl.gz")]
    for k in F: take(json.loads(l) for l in gzip.decompress(store.get(k)).decode().split("\n") if l)
POST = [(r"ordf", "Chair of the board"), (r"suppleant", "Deputy board member"), (r"verkst|\bvd\b", "Chief executive"), (r"likvidator", "Liquidator"), (r"arbetstagar", "Employee representative on the board"), (r"ledamot|styrelse", "Board member"), (r"bolagsman|komplement", "Partner")]
W = writer("sear-v1"); RECENT = f"{int(DAY[:4]) - 2}{DAY[4:]}"
for num, Y in C.items():
    b = company_bid("SE-ORGNR", num); new = max(Y); done = set(); st["companies with a named signer"] += 1
    for end in sorted(Y, reverse=True):
        d, P = Y[end]
        for who, post in P:   # one person can sign the report and the certificate, and hold two posts
            k = " ".join(sorted(norm(who))); role = next((e for p, e in POST if re.search(p, post.lower())), None) or "Signed the yearly report (board member or chief executive)"
            if (k, role) in done or k in done and role.startswith("Signed"): continue
            if k not in done: x = person_bid(f"SE-ORGNR-LOCAL:{num}|{k}"); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); st["people"] += 1
            done |= {k, (k, role)}; x = person_bid(f"SE-ORGNR-LOCAL:{num}|{k}"); live = end == new and d >= RECENT; st["posts, newest report" if live else "posts, earlier report"] += 1
            link(W, {"from": x, "to": b, "type": "officer_of", "role": role, "as_of": d, "status": "active" if live else "historic", "basis": "source_states", "conf": 0.6, "method": "unresolved_local", "ev": {"src": "se-bolagsverket-reports", "as_of": d, "seen": DAY, "url": "https://foretagsinfo.bolagsverket.se/sok-foretagsinformation-web/foretag"}})
if not TEST and st["companies with a named signer"] < 200_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
