"""Poland, Court and Economic Gazette (Monitor Sadowy i Gospodarczy, Ministry of Justice): every entry of the National Court Register since 2001, whole daily issues, no account: https://wyszukiwarka-msig.ms.gov.pl
The register's own interface masks people's names; the gazette prints them, as the law of 22 December 1995 orders: partners with their shares, board, supervisory board, holders of a power of procuration, liquidators.
Kept from each entry: company number, name, town, capital, day and running number of the entry, and who came, left or changed. NEVER kept: personal numbers (PESEL), which are cut out before anything is saved; addresses.
One file a year under src/pl-gazette/. Needs pdftotext (poppler-utils). Prints counts only.
Usage: pl_gazette.py YEAR [YEAR ...]   |   pl_gazette.py test ISSUE_ID [...]  (reads those issues, writes nothing to storage; `out=FOLDER` keeps the lines there)"""
import collections, gzip, json, os, re, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
A = "https://wyszukiwarka-msig.ms.gov.pl/api/Monitor/"; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; T0 = time.time()
def curl(u, to=None, m=300):
    for t in range(6):
        r = subprocess.run(["curl", "-sS", "--fail", "-m", str(m), "-A", UA, *(["-o", to] if to else []), u], capture_output=True)
        if r.returncode == 0: return r.stdout
        time.sleep(4 * (t + 1))
    raise SystemExit("not reachable: " + u)
def text(pdf):   # the register pages are set in three columns: each is read by itself, page by page, without page heads
    w, h = map(float, re.search(rb"Page size:\s+([\d.]+) x ([\d.]+)", subprocess.run(["pdfinfo", pdf], capture_output=True).stdout).groups()); C = []
    for a, b in ((0, .354), (.354, .654), (.654, 1)):
        C.append(subprocess.run(["pdftotext", "-x", str(int(w * a)), "-W", str(int(w * b) - int(w * a)), "-y", "75", "-H", str(int(h - 75 - 66)), pdf, "-"], capture_output=True).stdout.decode("utf-8", "replace").split("\f"))
    return "\n".join(c[i] for i in range(len(C[0])) for c in C if i < len(c))
PES = re.compile(r"(?<!\d)\d{11}(?!\d)"); HEAD = re.compile(r"(?:^|\n)\s*Poz\. (\d+)\. "); dmy = lambda x: "-".join(reversed(x.split("."))) if x else None
ENT = re.compile(r"^(.*?)\s*KRS (\d{10})\..*?W dniu (\d\d\.\d\d\.\d{4}) (?:r\. )?dokonano (wpisu do|wykreślenia z)\w* ?rejestru KRS(?: nr (\d+))?(.*)$", re.S)
SEG = re.compile(r"(?:Dz\. (\d)\.? )?(?<!P)Rub\. ?(\d{1,2})\.?(?=\s)|(PRub\.)"); ITEM = re.compile(r"(?<!\S)(\d{1,4}) 1\. (?=\S)"); FIELD = re.compile(r"(?<!\S)([2-9]|1[0-2])\. "); ACT = re.compile(r"(wykreślić:|wpisać:)"); FOR = re.compile(r"(?<!\S)(\d{1,4}) \(dla pozycji: (1\. .*?)\)(?= |$)")
ORG = re.compile(r"\b(SPÓŁK\w*|SP\. ?Z|S\.A\.?|SPÓŁDZIELNIA|FUNDACJA|STOWARZYSZENIE|GMINA|POWIAT|WOJEWÓDZTWO|SKARB PAŃSTWA|MIASTO|LIMITED|LTD\.?|LLC|INC\.?|GMBH|B\.? ?V\.?|N\.?V\.?|S\.?A\.?R\.?L\.?|S\.?R\.?L\.?|A/S|AB|AG|SE|PLC|HOLDINGS?|FUNDUSZ|BANK|INVESTMENTS?|GROUP|COMPANY|CORPORATION|UNIWERSYTET|PRZEDSIĘBIORSTWO|ZAKŁAD\w*|CENTRUM|INSTYTUT|IZBA|ZWIĄZEK|TOWARZYSTWO|PARAFIA|S\.P\.A\.?|S\.R\.O\.?|KG|OY|APS|UAB|KFT|ZRT)(?=\W|$)")
def fields(x):   # "MIKUCKI 2. PIOTR 3. 78... 5. 2.000 UDZIALOW ... 6. NIE" -> {1: .., 2: .., 5: ..}
    o, last, at = {}, 1, 0
    for m in FIELD.finditer(x):
        n = int(m[1])
        if n > last: o[last] = x[at:m.start()].strip(" ,;"); last, at = n, m.end()
    o[last] = x[at:].strip(" ,;"); return o
def party(f):   # [name, company number or None, 'p' or 'c']
    a, b = f.get(1, ""), f.get(2, ""); krs = f.get(4, "") if re.fullmatch(r"\d{10}", f.get(4, "")) and int(f[4]) else None
    if b and re.search(r"[A-ZĄĆĘŁŃÓŚŹŻ]{2}", b, re.I) and not krs and not ORG.search(a) and not re.search(r"\d{3}", a + b) and len(a) < 60 and len(b) < 60: return [f"{b} {a}", None, "p"]
    a = re.sub(r"^-+$", "", a)
    return [a, krs, "c"] if len(a) > 2 and len(a) < 300 and (krs or ORG.search(a) or not b) and not re.fullmatch(r"[\d\W]+", a) else None
def one(e, st):
    m = ENT.match(e)
    if not m: st["entries without the usual words"] += 1; return None
    nm, krs, day, act, nr, body = m.groups(); o = {"k": krs, "d": dmy(day), "n": int(nr or 0), "c": re.sub(r"\s*\.\s*$", "", nm).strip()}
    if act.startswith("wykreś"): o["gone"] = 1
    S = list(SEG.finditer(body)); dz = 1; rub = 0; sub = 0
    for i, s in enumerate(S):
        x = body[s.end(): S[i + 1].start() if i + 1 < len(S) else len(body)].strip()
        if s[3]: sub = 1
        else: dz = int(s[1] or dz); rub = int(s[2]); sub = 0
        if dz == 1 and rub == 2 and not sub and "t" not in o:
            q = re.findall(r"miejscowość ([A-ZĄĆĘŁŃÓŚŹŻ .()\-]+?)(?= 2\.| ulica| nr domu| kod| poczta| wpisać| wykreślić|$)", x)
            if q: o["t"] = q[-1].strip()
        if dz == 1 and rub == 8 and not sub:
            q = re.findall(r"(?<!\S)1\. ([\d .]+(?:,\d+)?)\s*(?:ZŁ|PLN|EUR)", x)
            if q: o["cap"] = q[-1].strip()
        if dz == 4 or dz == 5 or dz == 3: continue
        if dz == 6:
            if rub == 1 and not sub and re.search(r"wpisać|^ ?\w* ?1 1\.|Likwidacja 1", x): o["liq"] = 1
            if rub == 5 and not sub: o["bankr"] = 1
        sec = "W" if dz == 1 and rub == 7 and not sub else "Z" if dz == 2 and rub == 1 and sub else "N" if dz == 2 and rub == 2 and sub else "P" if dz == 2 and rub == 3 and not sub else "L" if dz == 6 and rub == 1 and sub else None
        if not sec:
            if dz == 2 and rub == 1 and not sub:   # the kind of body: management board, partners who represent, ...
                q = re.search(r"(?<!\S)1 1\. ([A-ZĄĆĘŁŃÓŚŹŻ ]{4,80}?)(?= 2\.| 3\.|$)", x)
                if q and "WSPÓLNICY" in q[1]: o["rp"] = 1
            continue
        P = ACT.split(x); mode = "+"; cur = None
        for y in P:
            if y == "wykreślić:": mode = "-"; continue
            if y == "wpisać:": mode = "+"; continue
            Y, at = [], 0   # what stands before "(dla pozycji: ...)" belongs to the person named before it
            for q in FOR.finditer(y): Y.append((cur, y[at:q.start()])); cur = party(fields(q[2][3:])); at = q.end()
            Y.append((cur, y[at:]))
            for who, z in Y:
                its = list(ITEM.finditer(z))
                if not its and who:   # a change to one person's line: new role or new share
                    v = fields("- " + z.strip()).get(5)
                    if v and mode == "+": o.setdefault("ch", []).append([sec, who, v[:160]]); st["changes of a role or share"] += 1
                    continue
                for j, it in enumerate(its):
                    f = fields(z[it.end(): its[j + 1].start() if j + 1 < len(its) else len(z)].strip()); p = party(f)
                    if not p: st["lines without a clear name"] += 1; continue
                    v = f.get(5) if sec in "WZ" else f.get(4) if sec == "P" else None; v = None if v and re.match(r"(?:TAK|NIE)\b", v) else v
                    whole = sec == "W" and ("jedynego akcjonariusza" in x[:80] or f.get(6, "").startswith("TAK") and "UDZIA" in (v or ""))
                    o.setdefault("in" if mode == "+" else "out", []).append([sec, p, (v or "")[:160] or None, *([1] if whole else [])]); st[("in " if mode == "+" else "out ") + sec] += 1
    return o
def issue(a):
    i, day = a; st = collections.Counter(); out = []
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "a.pdf"); curl(f"{A}Download?id={i}&fileId=true", f); t = text(f)
    t = re.sub(r"-\n-(?=\w)", "-", t); t = re.sub(r"(?<=\w)-\n(?=\w)", "", t); H = list(HEAD.finditer(t))
    for k, m in enumerate(H):
        e = t[m.end(): H[k + 1].start() if k + 1 < len(H) else len(t)]
        if "rejestru KRS" not in re.sub(r"\s+", " ", e[:1500]): continue
        e = re.sub(r"wy ?kre ?ślić ?:", "wykreślić:", re.sub(r"wpi ?sać ?:", "wpisać:", " ".join(e.split()))); st["entries"] += 1; o = one(e, st)
        if o and (o["n"] == 1 or len(o) > 4): out.append(PES.sub("", json.dumps(o, ensure_ascii=False, separators=(",", ":"))))
    st["companies' entries kept"] = len(out); return i, day, st, out
if __name__ == "__main__":
    B = [x for x in sys.argv[1:] if x != "test" and not x.startswith("out=")]; TEST = "test" in sys.argv; OUT = next((x[4:] for x in sys.argv if x.startswith("out=")), None); st = collections.Counter()
    if TEST: J = {"test": [(int(x), "") for x in B]}
    else:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
        J = {y: [(x["id"], x["date"][:10]) for x in json.loads(curl(f"{A}GetFiles?year={y}", m=90))] for y in B}
    for y, L in J.items():
        lines = []
        with ProcessPoolExecutor(int(os.environ.get("READERS", "0")) or os.cpu_count()) as ex:
            for i, day, s, out in ex.map(issue, L): st.update(s); lines += out
        print("pl gazette", y, len(L), "issues", len(lines), "entries", dict(st), round(time.time() - T0), "s", flush=True)
        if OUT: open(os.path.join(OUT, f"{y}.jl"), "w").write("\n".join(lines))
        if not TEST:
            if len(L) > 200 and len(lines) < (1000 if y == time.strftime("%Y") else 5000): raise SystemExit(f"{y}: only {len(lines)} entries read, nothing saved")
            store.put(f"src/pl-gazette/{y}.jl.gz", gzip.compress("\n".join(lines).encode(), 6))
