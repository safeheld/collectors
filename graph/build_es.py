"""Spain into the graph from BORME, the official gazette of the company registers (acts published from 2009 on). Every registered act
of a company is read in date order: formation, name changes, seat, capital, directors, sole shareholder, insolvency, dissolution.
A Spanish company name is unique by law, so the cleaned legal name identifies the company; name changes are followed back to
the first name, so one company keeps one permanent ID. Powers of attorney are left out. Prints counts only."""
import collections, datetime, gzip, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import foreign
T = "/tmp/es"; NB = 128; os.makedirs(T, exist_ok=True); DAY = time.strftime("%Y-%m-%d")
SPAIN = [(r"SOCIEDAD (DE RESPONSABILIDAD )?LIMITADA PROFESIONAL|S L P( U)?|SLPU?", "SLP"), (r"SOCIEDAD (DE RESPONSABILIDAD )?LIMITADA LABORAL|S L L|SLL", "SLL"),
         (r"SOCIEDAD (DE RESPONSABILIDAD )?LIMITADA( NUEVA EMPRESA| UNIPERSONAL| DE FORMACION SUCESIVA)?|S L N E|SLNE|S L U|SLU|S R L( U)?|SRLU?|S L", "SL"),
         (r"SOCIEDAD ANONIMA LABORAL|S A L|SAL", "SAL"), (r"SOCIEDAD ANONIMA DEPORTIVA|S A D|SAD", "SAD"), (r"SOCIEDAD ANONIMA( UNIPERSONAL| EUROPEA)?|S A U|SAU|S A", "SA"),
         (r"SOCIEDAD COOPERATIVA\b.*|S COOP\b.*|SCOOP\b.*", "SCOOP"), (r"AGRUPACION DE INTERES ECONOMICO|A I E", "AIE"), (r"SOCIEDAD CIVIL PROFESIONAL|S C P", "SCP")]
SPAIN = [(re.compile(rf"\b(?:{a})$"), b) for a, b in SPAIN]; ESFORM = re.compile(r" (SL|SA|SLP|SLL|SAL|SAD|SCOOP|AIE|SCP|SGPS|SGR|SICAV|SOCIMI)$")
FOREIGN = re.compile(r"\b(LIMITED|LTD|PLC|LLC|LLP|INC|INCORPORATED|CORP|CORPORATION|GMBH|AG|KG|BV|B V|NV|N V|SARL|S A R L|SAS|SPA|S P A|LDA|LIMITADA|AB|APS|OY|SE|HOLDINGS?|COMPANY|FUND|TRUST|S C A|SCA|SCSP|SICAV)$")
JUNK = re.compile(r"\s*\(R\.? ?M\.?[^)]*\)?|\s+EN LIQUIDACI[OÓ]N\b.*", re.I)
def ckey(n):
    s = " ".join(norm(JUNK.sub("", n)))
    s = re.sub(r" EN LIQUIDACION$| UNIPERSONAL$", "", s)
    for a, b in SPAIN:
        x = a.sub(b, s)
        if x != s: return x if len(x) > len(b) + 2 else None
    return s if len(s) >= 5 else None
FIRST = re.compile(r"^(.{3,120}?\b(?:S\.? ?L\.? ?[UPL]?\.?|S\.? ?A\.? ?[UL]?\.?|SOCIEDAD (?:DE RESPONSABILIDAD )?LIMITADA|SOCIEDAD AN[OÓ]NIMA)(?: UNIPERSONAL| PROFESIONAL| LABORAL)?)(?=[.,;\s]|$)", re.I)
def lines(y): 
    seen = set()   # the year's history, then the daily files, which overlap by a few days
    for k in [f"src/notices/es/{y}.tsv.gz"] + sorted(k for k, _ in store.ls("src/notices/es/d") if k.startswith(f"src/notices/es/d{y}")):
        d = store.get(k)
        block = None; cut = False
        for line in gzip.decompress(d).decode("utf-8", "ignore").split("\n") if d else []:
            x = line.split("\t")
            if len(x) >= 6:   # after a page break inside an entry the next company's acts were read as this one's: leave the rest of the block out
                if (x[0], x[2]) != block: block = (x[0], x[2]); cut = False
                elif cut: continue
                if "Verificable en" in x[4] or "cve:" in x[5] or "boe.es" in x[5]: cut = True; continue
            if len(x) < 6 or not re.match(r"\d{4}-\d\d-\d\d$", x[0]): continue
            if x[0] >= f"{y}-12-01" or "/d" in k:   # only the overlap needs checking
                h = hash((x[0], x[2], x[3], x[4], x[5][:150]))
                if h in seen: continue
                seen.add(h)
            yield x
def names(y):   # pass 1: every company name, the names companies were formed under, and the name changes
    ks, born, ren = set(), set(), []
    for x in lines(y):
        k = ckey(x[2])
        if not k: continue
        ks.add(k)
        if x[3] == "Constitución": born.add(k)
        elif x[3] == "Cambio de denominación social":
            m = FIRST.match(x[5] or x[4]); o = ckey(m.group(1)) if m else None
            if o and o != k: ren.append((x[0], k, o))
    return ks, born, ren
ROOT, KNOWN = {}, set()
def root(k): return ROOT.get(k, k)
def split(y):   # pass 2: every act filed under its company
    f = [open(f"{T}/{b:03d}-{y}.tsv", "w") for b in range(NB)]; n = 0
    for x in lines(y):
        k = ckey(x[2])
        if not k: continue
        r = root(k); f[int(hashlib.sha1(r.encode()).hexdigest()[:4], 16) % NB].write("\t".join((r, x[0], x[1], x[2], x[3], x[4], x[5])) + "\n"); n += 1
    for h in f: h.close()
    return n
ROLE = [(r"ADM\W*UNICO|ADMINISTRADOR UNICO", "Sole administrator"), (r"ADM\W*SOLID|ADMR\W*SOL", "Joint and several administrator"), (r"ADM\W*(MANCOM|CONJUNTO)", "Joint administrator"),
        (r"CON\W*DELEGADO|CONS\W*DEL|CONSEJERO DELEGADO", "Managing director"), (r"SECRENOCONSJ|SECR.*NO", "Secretary (not a director)"), (r"VICEPRES", "Vice chair"), (r"^PRESIDENTE?$|^PRESID", "Chair"), (r"^CONSEJERO|^CONSJ", "Director"),
        (r"^SECRETARIO|^SECRET", "Secretary"), (r"^LIQ", "Liquidator"), (r"^AUDIT|^AUD\W", "Auditor")]
ROLE = [(re.compile(a), b) for a, b in ROLE]
def role(r):
    r = " ".join(re.sub(r"^\W+", "", r or "").upper().replace("Ú", "U").split())
    return next((b for a, b in ROLE if a.search(r)), None)
PERSON = re.compile(r"^[A-ZÀ-ÝÑÇ'ºª.\- ]{6,60}$")
def party(n):   # who is named: ("es", id, name) a Spanish company, ("x", id, name) a foreign one, ("p", None, name) a person
    n = re.split(r"\.\s+[A-Z][a-zé]|\bcve:", n)[0].strip(" .,;").upper()
    if len(n) < 5 or re.search(r"\d{4}|HTTP", n): return None
    k = ckey(n)
    if k and ESFORM.search(" " + k): return ("es", company_bid("ES-NAME", root(k)), n)
    if FOREIGN.search(" ".join(norm(n))): return ("x", foreign.bid(None, None, n)[0], n)
    return ("p", None, n) if PERSON.match(n) and 2 <= len(n.split()) <= 8 else None
def ymd(d, m, y): 
    try: return datetime.date(int(y) + (0 if len(y) == 4 else 1900 if int(y) > 40 else 2000), int(m), int(d)).isoformat()
    except ValueError: return None
def build(b):
    rows = collections.defaultdict(list); out = collections.defaultdict(list); st = collections.Counter(); stub = {}
    for y in range(2009, datetime.date.today().year + 1):
        p = f"{T}/{b:03d}-{y}.tsv"
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"): x = line.rstrip("\n").split("\t"); rows[x[0]].append(x[1:])
    def put(kind, k, r): out[(kind, shard(k))].append(json.dumps(r, ensure_ascii=False, separators=(",", ":")))
    for k, L in rows.items():
        L.sort(key=lambda x: x[0]); cb = company_bid("ES-NAME", k); off, own, ev, past = {}, {}, [], []
        e = {"bid": cb, "kind": "company", "name": None, "ids": [f"ES-BORME:{k}"], "country": "ES", "status": "Active"}; old = []
        for d, prov, nm, act, rl, det in L:
            nm = JUNK.sub("", nm).strip(" .,"); e["region"] = prov.split("/")[0].title()
            if e["name"] and e["name"] != nm and ckey(e["name"]) != ckey(nm): old.append(e["name"])
            e["name"] = nm
            if act == "Constitución":
                m = re.search(r"operaciones: (\d{1,2})\.(\d{1,2})\.(\d{2,4})", det); e["founded"] = ymd(*m.groups()) if m else d
                m = re.search(r"Objeto social: (.+?)(?:\. Domicilio:|$)", det); e["activity"] = m.group(1)[:160] if m else None
                m = re.search(r"Domicilio: (.+?\(([^)]+)\))", det)
                if m: e["address"] = m.group(1); e["city"] = m.group(2).title()
                st["formed_since_2009"] += 1
            elif act == "Cambio de domicilio social":
                m = re.match(r"(.+?\(([^)]+)\))", det)
                if m: e["address"] = m.group(1); e["city"] = m.group(2).title()
            elif act == "Extinción": e["status"] = "Dissolved"; e["dissolved"] = d
            elif act == "Disolución" and e["status"] == "Active": e["status"] = "In liquidation"
            elif act == "Situación concursal":
                op = next((x for x in reversed(ev) if not x["to_date"]), None)
                if "conclusi" in det or "cumplimiento de convenio" in det:
                    if op: op["to_date"] = d; op["outcome"] = "proceeding closed by the court"
                elif "fase de liquid" in det or "plan de liquid" in det:
                    if op and op["event"] != "insolvent_liquidation": op["to_date"] = d; op["outcome"] = "converted"; op = None
                    if not op: ev.append({"event": "insolvent_liquidation", "from_date": d, "to_date": None})
                elif not op and "declaraci" in det: ev.append({"event": "insolvency_proceeding", "from_date": d, "to_date": None})
                elif op and "aprobaci" in det and "convenio" in det: op["to_date"] = d; op["outcome"] = "creditors' agreement approved by the court"
            elif act in ("Nombramientos", "Reelecciones", "Ceses/Dimisiones", "Revocaciones"):
                r = role(rl)
                if not r: continue
                for n in det.split(";"):
                    p = party(n)
                    if not p: st["officer_name_unread"] += 1; continue
                    q = (r, " ".join(norm(p[2])))
                    if act in ("Nombramientos", "Reelecciones"):
                        if r == "Sole administrator":
                            for z in [z for z in off if z[0] in ("Sole administrator", "Joint and several administrator", "Joint administrator") and z != q]: past.append((z, off.pop(z), d))
                        if r == "Liquidator":
                            for z in [z for z in off if "administrator" in z[0].lower()]: past.append((z, off.pop(z), d))
                        off.setdefault(q, (d, p))
                    elif q in off: past.append((q, off.pop(q), d))
            elif act == "Declaración de unipersonalidad" and "Socio" in rl:
                p = party(det)
                if p:
                    own = {**{z: (*v[:2], d) if len(v) == 2 else v for z, v in own.items()}, " ".join(norm(p[2])): (d, p)}
        e["former_names"] = list(dict.fromkeys(old))[-5:] or None; e["last_act"] = L[-1][0]; e["ev"] = {"src": "es-borme", "seen": DAY, "file": f"BORME {L[-1][0]}"}
        put("entities", cb, {a: v for a, v in e.items() if v}); put("ids", cb, {"id": f"ES-BORME:{k}", "bid": cb, "method": "unique_legal_name"}); st["companies"] += 1; st["status_" + e["status"]] += 1
        dead = e.get("dissolved")
        def who(p):
            if p[0] == "p": x = "pe_" + h16(f"ES-PERSON-LOCAL:{k}|{' '.join(norm(p[2]))}"); stub[x] = {"bid": x, "kind": "person", "name": p[2].title(), "ev": {"src": "es-borme", "seen": DAY}}; return x, "unresolved_local", 0.5
            if p[0] == "x": stub[p[1]] = {"bid": p[1], "kind": "company", "name": p[2], "identity": "unresolved", "ev": {"src": "es-borme", "seen": DAY}}; return p[1], "name", 0.6
            kk = root(ckey(p[2]))
            if kk not in KNOWN: stub[p[1]] = {"bid": p[1], "kind": "company", "name": p[2], "ids": [f"ES-BORME:{kk}"], "country": "ES", "ev": {"src": "es-borme", "seen": DAY}}
            return p[1], "unique_legal_name", 0.95
        def link(p, d0, d1, rec):
            x, m, c = who(p)
            if x == cb: return
            l = {"from": x, "to": cb, **rec, "from_date": d0, "to_date": d1, "status": "ended" if d1 else "active", "basis": "source_states", "conf": c, "method": m, "ev": {"src": "es-borme", "seen": DAY, "url": f"https://www.boe.es/borme/dias/{d0[:4]}/{d0[5:7]}/{d0[8:]}/"}}
            put("links", cb, l); st[rec["type"] + ("_ended" if d1 else "")] += 1
            if shard(x) != shard(cb): put("links", x, l)
        for (r, _), (d0, p) in off.items(): link(p, d0, dead, {"type": "officer_of", "role": r})
        for (r, _), (d0, p), d1 in past:
            if d1 >= "2023": link(p, d0, d1, {"type": "officer_of", "role": r})
        for v in own.values(): link(v[1], v[0], v[2] if len(v) == 3 else dead, {"type": "controls", "share_band": "100%", "control": ["sole shareholder"]})
        for x in ev:
            if not x["to_date"] and (dead or x["from_date"] < f"{datetime.date.today().year - 8}"): x["to_date"] = dead or x["from_date"]
            put("links", cb, {"from": cb, "to": cb, "type": "event", **x, "status": "ended" if x["to_date"] else "active", "basis": "source_states", "ev": {"src": "es-borme", "seen": DAY, "url": f"https://www.boe.es/borme/dias/{x['from_date'][:4]}/{x['from_date'][5:7]}/{x['from_date'][8:]}/"}}); st[x["event"]] += 1
    for x, r in stub.items(): put("entities", x, r); st["stub_" + r["kind"] + ("_foreign" if r.get("identity") else "")] += 1
    return {k: "\n".join(v) + "\n" for k, v in out.items()}, st
def lei(i):   # Spanish LEI holders whose legal name is a registered Spanish name
    out = []; d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"src":"gleif"' not in line or '"country":"ES' not in line: continue
        e = json.loads(line); k = ckey(e.get("name") or "")
        if k and root(k) in KNOWN: out.append((e["bid"], company_bid("ES-NAME", root(k))))
    return out
def main():
    ctx = get_context("fork"); years = range(2009, datetime.date.today().year + 1); born, ren = set(), []
    with ctx.Pool(4) as pool:
        for ks, bo, re_ in pool.imap_unordered(names, years): KNOWN.update(ks); born |= bo; ren += re_
    print("names", len(KNOWN), "formed", len(born), "name changes", len(ren), flush=True)
    for d, k, o in sorted(ren):   # the new name leads back to the first one; a name another company was formed under is not a rename
        r = root(o); 
        if k in born or k == r or k in ROOT: continue
        ROOT[k] = r
    KNOWN.update(root(k) for k in list(KNOWN)); print("followed", len(ROOT), flush=True)
    with ctx.Pool(4) as pool: print("acts", sum(pool.imap_unordered(split, years)), flush=True)
    W = Writer("es-v1", ["entities", "ids", "links"]); st = collections.Counter()
    with ctx.Pool(4, maxtasksperchild=8) as pool:
        for n, (o, s) in enumerate(pool.imap_unordered(build, range(NB))):
            st.update(s)
            for (kind, i), t in o.items(): W.f[(kind, i)].write(t); W.counts[kind] += t.count("\n")
            if n % 16 == 15: print(n + 1, st["companies"], flush=True)
    with ctx.Pool(4) as pool:
        for res in pool.imap_unordered(lei, range(NS)):
            for a, c in res:
                l = {"from": a, "to": c, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.94, "method": "country+unique_legal_name", "ev": {"src": "buckingham-resolver", "seen": DAY}}
                W.put("links", a, l); W.put("links", c, l); st["joined_to_lei"] += 1
    print("spain", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
