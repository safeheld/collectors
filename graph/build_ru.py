"""ru-v1: Russia, the state register of legal entities as it stood in January and February 2022 (Federal Tax Service, published as open data by ofdata.ru, CC BY-SA 4.0).
Every legal entity since 2002, live and ended: owners with exact share and the first day on record, directors, managing companies, investment funds, the State, foreign parents with
their home country and registration number, mergers, and the tax office's own marks (an entry is not reliable, owners withheld, a director disqualified).
The personal tax number is used in memory only, to tell that two entries are one person. It is never written, not even scrambled: a person's ID comes from the oldest company number the person appears at.
Kept as a build of its own: its licence asks that a database made out of it is shared alike, so it is never mixed into another build.
  step 1  registers/ru_register.py  reads the published file into small pieces (RU_AT)
  step 2  build_ru.py [workers]     writes the build. Counts only."""
import collections, glob, gzip, json, multiprocessing as mp, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; import foreign, numpy as np, orjson, pycountry
AT = os.environ.get("RU_AT", "/home/claude/ru/x"); TMP = os.environ.get("RU_TMP", "/home/claude/ru/t"); os.makedirs(TMP, exist_ok=True); ROOT, SRC = "ru-v1", "ru-egrul"; EV = {"src": SRC, "seen": "2022-02-28"}
no = lambda d: {k: v for k, v in d.items() if v not in (None, "", [])}
LOW = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґў", "a b v g d e e zh z i y k l m n o p r s t u f kh ts ch sh shch _ y _ e yu ya i i ye g u".replace("_", "").split(" ")))
UP = str.maketrans({k.upper(): v.upper() for k, v in LOW.items()} | LOW); TI = str.maketrans({k.upper(): v.capitalize() for k, v in LOW.items()} | LOW)
SP = re.compile(r"\s+"); clean = lambda v: SP.sub(" ", str(v or "").replace("\u00a0", " ")).strip(" ,;")
FULL = [(re.compile(p, re.I), s) for p, s in ((r"^общество с ограниченной ответственностью\s*", "ООО "), (r"^(?:публичное акционерное общество)\s*", "ПАО "), (r"^открытое акционерное общество\s*", "ОАО "), (r"^закрытое акционерное общество\s*", "ЗАО "), (r"^непубличное акционерное общество\s*", "НАО "), (r"^акционерное общество\s*", "АО "), (r"^товарищество с ограниченной ответственностью\s*", "ТОО "))]
QT = re.compile(r"[\"«»“”„'`]+")
def cname(n): n = QT.sub(" ", clean(n)); return clean(n).upper().translate(UP)
def short(f):
    for r, s in FULL:
        if r.match(f): return r.sub(s, f)
    return f
pname = lambda n: clean(n).title().translate(TI)
ALPHA = {c.numeric: c.alpha_2 for c in pycountry.countries} | {"983": "XK"}; iso = lambda x: ALPHA.get(str(x or "").zfill(3))
END = {"407": "struck off by the tax office as inactive", "415": "struck off by the tax office: its entries were recorded as not reliable", "201": "liquidated", "203": "liquidated after bankruptcy", "202": "liquidated by court order", "304": "merged into another company", "306": "merged into another company", "302": "merged with others into a new company", "301": "changed into another legal form", "303": "split into several companies", "413": "liquidated by court order", "801": "registration declared a mistake", "414": "struck off: could not be liquidated"}
STAT = [(re.compile(r"(?i)исключении.*недостовер"), "about to be struck off: its entries were recorded as not reliable"), (re.compile(r"(?i)исключении"), "about to be struck off as inactive"), (re.compile(r"(?i)открыто конкурсное"), "bankrupt"), (re.compile(r"(?i)банкрот"), "insolvency proceedings"), (re.compile(r"(?i)ликвидац"), "in liquidation"), (re.compile(r"(?i)недействительн|ошибочн"), "registration declared void"), (re.compile(r"(?i)реорганизац"), "being reorganised")]
def form(l):
    l = str(l or ""); return ("Limited liability company (OOO)" if l in ("12300", "65", "49") else "Public joint-stock company (PAO)" if l == "12247" else "Joint-stock company (AO)" if l in ("12267", "67", "47", "12200") else "State or municipal institution" if l[:2] == "75" and len(l) == 5 and l != "75500" or l in ("72", "81", "82") else "State or municipal enterprise" if l[:3] in ("652", "651") or l in ("42", "43") else "Foundation" if l[:3] == "704" or l == "88" else
        "Cooperative" if l[:3] in ("201", "140", "141", "142", "143") or l in ("52", "85") else "Farm" if l in ("15300", "53") else "Association" if l[:3] in ("202", "206", "207") or l in ("83", "94", "96", "76") else "Religious organisation" if l == "71500" else "Autonomous non-profit organisation" if l in ("71400", "97") else "Limited partnership" if l == "11064" else "Private institution" if l == "75500" else None)
ROLE = [(re.compile(p, re.I), r) for p, r in ((r"управляющий\W+индивидуальн", "Manager under contract"), (r"исполня\w+ обязанн|и\.?\s*о\.?\s", "Acting head"), (r"генеральн\w* директор|гендиректор", "General director"), (r"исполнительн\w* директор", "Executive director"), (r"заместител", "Deputy head"), (r"директор", "Director"), (r"конкурсн\w* управл|внешн\w* управл|временн\w* управл|арбитражн", "Insolvency administrator"), (r"ликвид", "Liquidator"), (r"председатель правления", "Chair of the management board"), (r"председатель совета", "Chair of the board"), (r"председатель", "Chair"), (r"президент", "President"), (r"управляющ", "Manager"), (r"глава|начальник|заведующ|руководител", "Head"), (r"настоятель|имам", "Head of a religious community"), (r"главн\w* бухгалтер", "Chief accountant"))]
RS = {}
def role(r):
    r = clean(r)
    if r not in RS:
        if len(RS) > 50000: RS.clear()
        RS[r] = next((e for p, e in ROLE if p.search(r)), "Person who can act for the company")
    return RS[r]
GOOD = re.compile(r"^(19|20)\d\d-\d\d-\d\d$"); day = lambda d: d if isinstance(d, str) and GOOD.match(d) else None
def num(x): x = re.sub(r"\D", "", str(x or "")); return int(x) if x else 0
OG = IN = PI = PO = PR = PN = None
def firm_id(inn, ogrn):   # the company's own record, by register number, or by tax number where the entry gives only that
    o = num(ogrn)
    if 10**12 <= o < 10**13: return company_bid("RU-OGRN", str(o)), "official_id", 1.0
    i = num(inn)
    if i:
        k = int(np.searchsorted(IN, np.uint64(i)))
        if k < len(IN) and IN[k] == i: return company_bid("RU-OGRN", str(int(OG[k]))), "tax_number", 1.0
    return None, None, None
def who(inn, o, n):   # a person's ID: the oldest company number the person appears at, and a serial number where several people start at one company
    i = num(inn)
    if i:
        k = int(np.searchsorted(PI, np.uint64(i)))
        if k < len(PI) and PI[k] == i: return person_bid(f"RU-PERSON:{int(PO[k])}|{int(PR[k])}"), "tax_number", 0.98, int(PN[k])
    return person_bid(f"RU-PERSON-LOCAL:{o}|{' '.join(sorted(clean(n).upper().split()))}"), "unresolved_local", 0.5, None
def scan(p):   # first pass: which tax number belongs to which company, and at which companies a person appears
    a, b = [], []
    for l in gzip.open(p, "rb"):
        r = orjson.loads(l); o = num(r.get("o"))
        if not 10**12 <= o < 10**13: continue
        i = num(r.get("i"))
        if i: a.append((i, 0 if r.get("x") else 1, o))
        for w in r.get("w", ()):
            if w[0] == "F" and w[3]: b.append((num(w[3]), o))
        for m in r.get("m", ()):
            if m[0] != "X" and m[2]: b.append((num(m[2]), o))
    return np.array(a, dtype=np.uint64).reshape(-1, 3), np.array(b, dtype=np.uint64).reshape(-1, 2)
def index(files, n):
    global OG, IN, PI, PO, PR, PN
    A, B = [], []
    with mp.Pool(n) as P:
        for a, b in P.imap_unordered(scan, files, chunksize=8): A.append(a); B.append(b)
    a = np.concatenate(A); del A; a = a[np.lexsort((a[:, 2], a[:, 1], a[:, 0]))]; last = np.append(a[1:, 0] != a[:-1, 0], True); IN, OG = a[last, 0].copy(), a[last, 2].copy(); del a   # of several companies with one tax number, the live and newest
    b = np.concatenate(B); del B; b = b[np.lexsort((b[:, 1], b[:, 0]))]; b = b[np.append(True, (b[1:] != b[:-1]).any(axis=1))]; first = np.flatnonzero(np.append(True, b[1:, 0] != b[:-1, 0])); PI, PO = b[first, 0].copy(), b[first, 1].copy(); PN = np.diff(np.append(first, len(b))).astype(np.uint32); del b
    q = np.lexsort((PI, PO)); s = PO[q]; new = np.append(True, s[1:] != s[:-1]); start = np.maximum.accumulate(np.where(new, np.arange(len(s)), 0)); r = np.empty(len(s), np.uint32); r[q] = np.arange(len(s)) - start; PR = r
    print("tax numbers of companies", len(IN), "people with a tax number", len(PI), "at 10 companies or more", int((PN >= 10).sum()), "at 100 or more", int((PN >= 100).sum()), flush=True)
def build(a):
    w, files = a; F = {(k, i): open(f"{TMP}/{k}-{i:03d}.{w}", "wb", 1 << 15) for k in ("entities", "ids", "links") for i in range(NS)}; st = collections.Counter(); D = orjson.dumps
    def put(k, b, r): F[(k, int(b[3:5], 16))].write(D(r) + b"\n")
    def both(l): l = no(l); put("links", l["from"], l); l["to"] != l["from"] and put("links", l["to"], l)
    def person(n, al, inn, o, c):
        x, m, cf, k = who(inn, o, n); put("entities", x, no({"bid": x, "kind": "person", "name": pname(n), "name_local": clean(n).title(), "former_names": [pname(al)] if al else None, "country": c or "RU", "nationality": c, "companies": k if k and k > 1 else None, "method": m, "ev": EV})); st["people_" + m] += 1; return x, m, cf
    def body(n, c, **kw):   # the State, a region, a fund, or a company of which only the name is given
        b = company_bid("FOREIGN-NAME", f"{c}|{cname(n)}"); put("entities", b, no({"bid": b, "kind": "company", "name": cname(n), "name_local": clean(n), "country": c, "identity": "unresolved", "ev": EV, **kw})); return b
    def firm(n, inn, ogrn):
        b, m, cf = firm_id(inn, ogrn); return (b, m, cf) if b else (body(short(clean(n)), "RU"), "name", 0.6) if n else (None, None, None)
    def mark(b, kind, d, words, **kw): both({"from": b, "to": b, "type": "event", "event": "register_mark", "mark": kind, "headline": words, "from_date": day(d), "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": EV, **kw}); st["mark_" + kind] += 1
    for p in files:
        for l in gzip.open(p, "rb"):
            r = orjson.loads(l); o = num(r.get("o"))
            if not 10**12 <= o < 10**13: st["left_out"] += 1; continue
            b = company_bid("RU-OGRN", str(o)); f = clean(r.get("f") or r.get("n")); s = clean(r.get("n")) or short(f); x = day(r.get("x")); words = r.get("s") or (); state = next((e for q, e in STAT for t in words if q.search(t or "")), None); ids = [f"RU-OGRN:{o}"] + ([f"RU-INN:{r['i']}"] if r.get("i") else [])
            cap = None
            try: cap = float(r.get("c") or 0) or None
            except ValueError: pass
            nm = cname(s) or cname(short(f))
            if not nm: st["no_name"] += 1; nm = f"RUSSIAN COMPANY {o}"
            put("entities", b, no({"bid": b, "kind": "company", "name": nm, "name_en": clean(QT.sub(" ", r["e"])) if r.get("e") else None, "name_local": s, "name_full": f if f != s else None, "ids": ids, "country": "RU", "legal_form": form(r.get("l")), "status": "Ended" if x else state.capitalize() if state else "Active", "ended": x, "end_reason": END.get(str(r.get("xr")), "ended") if x else None, "founded": day(r.get("d")), "capital": cap, "capital_currency": "RUB" if cap else None, "address": clean(r.get("a")).title().translate(TI) or None, "activity_code": (r.get("k") or [None])[0], "ev": {**EV, "seen": day(r.get("v")) or EV["seen"]}}))
            for i in ids: put("ids", b, {"id": i, "bid": b, "method": "official_id"})
            st["companies"] += 1; st["companies_live"] += not x; stt = {"status": "ended", "to_date": x} if x else {"status": "active"}; W = r.get("w") or (); owned = False; tot = sum(q for q in ((w_[6] if w_[0] in "FR" else w_[9] if w_[0] == "I" else w_[7] if w_[0] == "G" else w_[5] if w_[0] == "P" else None) for w_ in W) if q)
            for w_ in W:
                t = w_[0]; un = None; kw = {}
                if t == "X": mark(b, "owners_withheld", w_[2], "The register withholds who owns this company", hidden={"F": "a person", "R": "a Russian company", "I": "a foreign company"}.get(w_[1])); st["owners_withheld"] += 1; continue
                if t == "F":
                    _, n, al, inn, d, pc, nom, un, c = w_
                    if not n: st["owner_without_name"] += 1; continue
                    z, m, cf = person(n, al, inn, o, iso(c))
                elif t == "R": _, n, inn, og, d, pc, nom, un = w_; z, m, cf = firm(n, inn, og)
                elif t == "I":
                    _, n, en, c, cn_, reg, ad, d, pc, nom, un, inn = w_; c = iso(c)
                    if c == "CN" and re.search(r"(?i)гонконг", f"{ad} {cn_}"): c = "HK"
                    if not n and not en: st["owner_without_name"] += 1; continue
                    own = foreign.national(c, reg) if c else None; nn = clean(en) or cname(n)
                    if own and not own.startswith("PL-NIP"): z, m, cf = company_bid(*own.split(":", 1)), "official_id", 0.95; st["foreign_by_own_number"] += 1; put("entities", z, no({"bid": z, "kind": "company", "name": nn, "name_local": clean(n), "country": c, "identity": "unresolved", "reg_no": clean(reg), "address": clean(ad).title().translate(TI) or None, "method": "named_abroad", "ev": EV}))
                    else: z, m = foreign.bid(c, reg, nn); cf = 0.9 if m == "country+reg_no" else 0.7; put("entities", z, no({"bid": z, "kind": "company", "name": nn, "name_local": clean(n), "country": c, "reg_no": clean(reg) or None, "address": clean(ad).title().translate(TI) or None, "identity": "unresolved", "method": m, "ev": EV}))
                    st["foreign_owners"] += 1; st["foreign_" + str(c)] += 1
                elif t == "G":
                    _, k, mo, rg, bd, d, pc, nom = w_; n = clean(mo) or clean(rg) or "Российская Федерация"; z = company_bid("RU-STATE", "RUSSIAN FEDERATION" if str(k) == "1" else cname(n)); m, cf = "name", 0.9; put("entities", z, no({"bid": z, "kind": "company", "name": "Russian Federation" if str(k) == "1" else cname(n), "name_local": n, "country": "RU", "legal_form": "Public body", "ev": EV})); kw = {"exercised_by": cname(bd[0]) if bd and bd[0] else None}; st["state_owned"] += 1
                else:
                    _, n, mg, d, pc, nom = w_
                    if not n: st["owner_without_name"] += 1; continue
                    z = company_bid("RU-FUND", cname(n)); m, cf = "name", 0.85; put("entities", z, {"bid": z, "kind": "company", "name": cname(n), "name_local": clean(n), "country": "RU", "legal_form": "Investment fund: its unit holders are not on the register", "ev": EV}); st["owned_by_fund"] += 1
                    if mg and (mg[0] or mg[2]):
                        g, gm, gc = firm(*mg)
                        if g: both({"from": g, "to": z, "type": "officer_of", "role": "Fund manager", "from_date": day(d), **stt, "basis": "source_states", "conf": gc, "method": gm, "ev": EV})
                if not z or z == b: st["own_shares"] += z == b; continue
                how = None
                if pc is None and nom and (cap or tot): whole = max(cap or 0, tot); pc = round(100 * nom / whole, 4) if whole and nom <= whole * 1.001 else None; how = "worked out from the paid share and the capital" if pc is not None else None
                if pc is not None: pc = min(100.0, pc)
                both({"from": z, "to": b, "type": "controls" if pc is None and len(W) == 1 or pc is not None and pc >= 25 else "holds_shares", "role": "Founder or shareholder", "share_pct": pc if pc is not None and pc >= 25 else None, "pct": pc if pc is not None and pc < 25 else None, "share_from": how, "from_date": day(d), **stt, "doubt": "The tax office recorded this entry as not reliable" if un else None, "doubt_since": un if isinstance(un, str) else None, "basis": "source_states", "conf": cf, "method": m, "ev": EV, **kw}); st["owners"] += 1; owned = True; st["owner_entry_not_reliable"] += bool(un)
            st["companies_with_owner"] += owned; st["live_with_owner"] += owned and not x
            for m_ in r.get("m") or ():
                if m_[0] == "X": mark(b, "director_withheld", m_[1], "The register withholds who runs this company"); continue
                n, al, inn, j, d, un, c, dq = m_; z, m, cf = person(n, al, inn, o, iso(c)); both({"from": z, "to": b, "type": "officer_of", "role": role(j), "role_local": clean(j) or None, "from_date": day(d), **stt, "doubt": "The tax office recorded this entry as not reliable" if un else None, "doubt_since": un if isinstance(un, str) else None, "disqualified_until": day(dq), "basis": "source_states", "conf": cf, "method": m, "ev": EV}); st["officers"] += 1; st["officer_entry_not_reliable"] += bool(un); st["disqualified"] += bool(dq)
            for n, inn, og, d in r.get("g") or ():
                z, m, cf = firm(n, inn, og)
                if z and z != b: both({"from": z, "to": b, "type": "officer_of", "role": "Managing company", "from_date": day(d), **stt, "basis": "source_states", "conf": cf, "method": m, "ev": EV}); st["managing_companies"] += 1
            for q in r.get("z") or ():
                if q[0] == "F" and q[1]: mark(b, "shares_pledged", q[3], "Shares in this company are pledged to a person", holder=pname(q[1]))
                elif q[0] == "R" and q[1]: mark(b, "shares_pledged", q[4], "Shares in this company are pledged to a company", holder=cname(short(q[1])), holder_id=firm_id(q[2], q[3])[0])
            if r.get("u"): mark(b, "address_not_reliable", r["u"] if isinstance(r["u"], str) else None, "The tax office recorded the registered address as not reliable")
            for n, inn, og, d in (r.get("su") or ())[:20]:
                z, m, cf = firm(n, inn, og)
                if z and z != b: both({"from": b, "to": z, "type": "succeeded_by", "how": "merged", "from_date": x or day(d), "basis": "source_states", "conf": cf, "method": m, "ev": EV}); st["succeeded_by"] += 1
    for f in F.values(): f.close()
    return st
def pack(a):   # one shard: the workers' pieces together, every line once, compressed and stored
    k, i = a; seen, out = set(), []
    for p in sorted(glob.glob(f"{TMP}/{k}-{i:03d}.*")):
        for l in open(p, "rb"):
            h = hash(l)
            if h not in seen: seen.add(h); out.append(l)
        os.remove(p)
    if out: store.put(f"src/graph/{ROOT}/{k}/{i:03d}.jl.gz", gzip.compress(b"".join(out), 6))
    return k, len(out)
if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2; files = sorted(glob.glob(f"{AT}/*.jl.gz")); assert files; t0 = time.time(); print("pieces", len(files), flush=True); index(files, n); print("indexed", round(time.time() - t0), "s", flush=True)
    st = collections.Counter(); parts = [(f"w{j}", files[j::n * 4]) for j in range(n * 4)]
    with mp.get_context("fork").Pool(n, maxtasksperchild=2) as P:
        for s in P.imap_unordered(build, parts): st += s; print("companies", st["companies"], round(time.time() - t0), "s", flush=True)
    C = collections.Counter()
    with mp.Pool(n) as P:
        for k, c in P.imap_unordered(pack, [(k, i) for k in ("entities", "ids", "links") for i in range(NS)]): C[k] += c
    store.put(f"src/graph/{ROOT}/meta.json", json.dumps({**st, "counts": C, "source": "ofdata.ru/open-data, EGRUL", "licence": "CC BY-SA 4.0", "as_of": "2022-02", "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode()); print(ROOT, dict(C), dict(st.most_common(80)), round(time.time() - t0), "s", flush=True)
