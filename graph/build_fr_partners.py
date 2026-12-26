"""frpart-v1: the named partners of French companies: who owns the property companies (SCI), general partnerships (SNC) and other firms whose partners answer for the debts.
1. The national register of companies, already held (raw/, read by build_fr.py): it names partners among the officers ("Gérant et associé indéfiniment responsable"). Here each of them becomes an owner
   of the company. They are the same person records as the directors already held, because the record's number is made in the same way: name and birth month as published.
2. The official bulletin of civil and commercial notices (BODACC A and B, DILA, 2008 on, Licence Ouverte 2.0, https://echanges.dila.gouv.fr/OPENDATA/BODACC/), only for companies whose partners the
   register does not name, mostly companies that have closed. A partner whose whole name is that of a director the register holds in the same company is that same person; any other stands alone.
No share is published. Kept: company, SIREN, partner, role, date. Not kept: addresses, birth names, names in use, traders in their own name. Prints counts only.
Usage: build_fr_partners.py | build_fr_partners.py test <folder of .taz files> <folder of raw .jl.gz files>"""
import collections, datetime, glob, gzip, io, json, os, re, sys, tarfile, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
URL = "https://echanges.dila.gouv.fr/OPENDATA/BODACC/"; st = collections.Counter(); T0 = time.time()
ROLE = r"(?:nomination (?:du |de la |de l'|d'un )|modification (?:du |de la |de l'))?(?:Co-)?(?:Pr[ée]sident|Vice-pr[ée]sident|G[ée]rant|Associ[ée]|Directeur|Directrice|Administrat|Liquidat|Commissaire|Membre|Repr[ée]sentant|Contr[ôo]leur|Fond[ée] de pouvoir|Dirigeant|Personne)[^:;]{0,90}?\s*:\s"
SPLIT = re.compile(r"(?:^|(?<=[;,.])\s*|\s)(" + ROLE + ")", re.I)
FORM = re.compile(r"^(?:(?:une?|la|le)\s+)?(?:St[ée]|Soci[ée]t[ée]|SAS|SASU|SARL|EURL|SA|SCI|SNC|SELARL|SELAS|GAEC|EARL|GFA|Association|Fondation|Groupement|Holding|Compagnie|Banque|Caisse|Autre personne|Personne morale|Entreprise)\b", re.I); SOFT = re.compile(r"HOLDING|INVEST|FINANC|IMMO|CONSEIL|PATRIM|PARTICIPATION|GROUP|CAPITAL", re.I)
HEAD = re.compile(r"^(?:St[ée]|Soci[ée]t[ée])\s+(?:civile(?: immobili[èe]re)?|par actions simplifi[ée]e|[àa] responsabilit[ée] limit[ée]e|anonyme|en nom collectif|en commandite(?: simple| par actions)?|de droit [ée]tranger|d'exercice lib[ée]ral|europ[ée]enne|\([^)]*\)|[àa] associ[ée] unique|[àa] capital variable|unipersonnelle|immobili[èe]re|\s)+", re.I)
TAILF = re.compile(r"\s*\((?:SARL|SAS|SASU|SA|SCI|SNC|EURL|SC|SCA|SCS|SELARL|SELAS|SOCI[ÉE]T[ÉE][^)]*|[A-Z]{2,6})\)\s*$", re.I)
CUT = re.compile(r"\s+nom d'usage\s*:|\s+n[ée]\s*\(e\)|\s+n[ée]e?\s+(?=[A-ZÀ-Ý]{2})|\s+repr[ée]sent[ée]e?\s+par\b|\s*;\s*(?:modification|nomination|d[ée]part)\b", re.I)
words = lambda s: " ".join(sorted(norm(s)))
NOTP = re.compile("commissaire|non[- ]associ|qui récupère le patrimoine", re.I); partner = lambda role: "ssoci" in (role or "").lower() and not NOTP.search(role)   # "Gérant non associé" is a manager who holds no part of the company
def parties(text):   # "Gérant associé : DUPONT Jean. Associé : DURAND, Marie." -> [(role, name)]; only partners
    p = SPLIT.split(clean(text)); out = []
    for role, name in zip(p[1::2], p[2::2]):
        role = role.rstrip(" :"); name = CUT.split(name)[0].strip(" ;,."); name = re.sub(r"\s*\([^)]*$", "", name)
        if partner(role) and 2 < len(name) < 120 and not re.search(r"\d{3}", name): out.append((role, name))
    return out
def who(name):   # ("company" or "person", the name as shown)
    t = TAILF.search(name)
    if t or FORM.search(name) or "," not in name and (is_org(name) or SOFT.search(name)): nm = TAILF.sub("", name).strip(); return "company", HEAD.sub("", nm).strip() or nm
    if "," in name and not re.match(r"^[A-ZÀ-Ý' -]{2,}\s+[A-ZÀ-Ý][a-zà-ÿ]", name): a, _, c = name.partition(","); nm = clean(f"{c} {a}".replace(",", " "))   # "Colas, Aymeric Alexandre"
    else: w = name.replace(",", " ").split(); up = [y for y in w if y.isupper() and len(y) > 1]; nm = " ".join([y for y in w if y not in up] + up) or name   # "REY Jean-Claude"
    return "person", nm.title() if nm.isupper() else nm
# ---- the bulletin's files: one archive a year to 2016 and from 2022, one folder a year between, and the running year
links = lambda u: re.findall(r'href="([^"?/][^"]*)"', curl(u, 120).decode("utf-8", "replace"))
def daily():   # (file name, its bytes) of every daily file of notices A and B
    if TEST:
        for f in sorted(glob.glob(ARGS[0] + "/*.taz")): yield os.path.basename(f), open(f, "rb").read()
        return
    H = links(URL + "FluxHistorique/"); have = {int(re.search(r"20\d\d", h).group()): h for h in H if re.search(r"20\d\d", h)}; now = datetime.date.today().year; gone = [y for y in range(2008, now) if y not in have]
    if gone: raise SystemExit(f"years missing from the site, nothing written: {gone}")
    for y in range(2008, now + 1):
        n0 = st["daily files"]; h = have.get(y) if y < now else None
        if h and ".tar" in h:
            curl(f"{URL}FluxHistorique/{h}", 3600, "/tmp/bodacc.tar")
            with tarfile.open("/tmp/bodacc.tar", "r|*") as t:
                for m in t:
                    if m.isfile() and re.match(r"(RCS-[AB]_)?BX[AB]\d+\.taz$", os.path.basename(m.name)): yield os.path.basename(m.name), t.extractfile(m).read()
            os.remove("/tmp/bodacc.tar")
        else:
            at = URL + (f"FluxHistorique/{h}" if h else "FluxAnneeCourante/")
            for f in links(at):
                if re.match(r"(RCS-[AB]_)?BX[AB]\d+\.taz$", f): 
                    for n_try in range(4):   # now and then the site answers with a page in place of the file: asked again, more slowly each time
                        b = curl(at + f, 300)
                        if b[:2] in (b"\x1f\x8b", b"\x1f\x9d"): break
                        time.sleep(15 * (n_try + 1))
                    yield f, b; time.sleep(0.1)
        n = st["daily files"] - n0; print(y, "daily files", n, "partner entries so far", st["partner entries in the bulletin"], round(time.time() - T0), "s", flush=True)
        if n < (300 if y < now else 20 * datetime.date.today().month): raise SystemExit(f"only {n} daily files for {y}: nothing written")
def plain(b, f):   # up to about 2016 the daily files are packed with the old Unix "compress", which Python cannot open; gzip opens both kinds
    r = subprocess.run(["gzip", "-dc"], input=b, capture_output=True)
    if r.returncode not in (0, 2) or len(r.stdout) < 512:   # a handful of days the site itself holds broken are left out and counted; more than that stops the job
        st["daily files that cannot be opened"] += 1; print(f"{f} cannot be opened: {len(b)} bytes, starts {b[:12]!r}", flush=True)
        if st["daily files that cannot be opened"] > 15: raise SystemExit("too many daily files cannot be opened: nothing written")
        return None
    return r.stdout
AVIS = re.compile(rb"<avis>.*?</avis>", re.S)
def day_of(b):
    m = re.search(rb"<date[Pp]arution>\s*([^<]+)<", b); s = m.group(1).decode().strip() if m else ""; m = re.match(r"(\d\d)/(\d\d)/(\d{4})", s); return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else iso(s) or ""
CO, REL = {}, {}   # by SIREN, as a number: name and form; and the latest word on each partner
for f, b in daily():
    st["daily files"] += 1
    b = plain(b, f)
    if b is None: continue
    with tarfile.open(fileobj=io.BytesIO(b), mode="r:") as t:
        for m in t:
            if not m.name.endswith(".xml"): continue
            x = t.extractfile(m).read(); e = re.match(rb'<\?xml[^>]*encoding="([^"]+)"', x); enc = e.group(1).decode() if e else "utf-8"; day = day_of(x)
            for a in AVIS.finditer(x):
                st["notices"] += 1
                if b"ssoci" not in a.group() and b"SSOCI" not in a.group(): continue
                try: el = ET.fromstring(f'<?xml version="1.0" encoding="{enc}"?>'.encode() + a.group())
                except ET.ParseError: st["notice not readable"] += 1; continue
                for p in el.iter("personne"):
                    pm = p.find(".//personneMorale")
                    if pm is None: continue
                    s = re.sub(r"\D", "", next((y.text for y in pm.iter() if y.tag in ("numeroIdentification", "numeroIdentificationRCS") and y.text), "") or next((y.text for y in p.iter() if y.tag in ("numeroIdentification", "numeroIdentificationRCS") and y.text), "")); adm = next((y.text for y in p.iter("administration") if y.text), None)
                    if len(s) != 9 or not adm: continue
                    P = parties(adm); s = int(s)
                    if not P: continue
                    CO[s] = (clean(next((y.text for y in pm.iter("denomination") if y.text), "")), sys.intern(clean(next((y.text for y in pm.iter("formeJuridique") if y.text), ""))))
                    for role, name in P:
                        k = words(name); r = REL.setdefault(s, {})
                        if k not in r or day >= r[k][2]: r[k] = (sys.intern(role), name, day)
                        st["partner entries in the bulletin"] += 1
print("the bulletin is read", dict(st), flush=True)
# ---- the register: its own partners become owners; its directors are kept only for the companies the bulletin names partners for
W = writer("frpart-v1"); done = bytearray(125_000_000); DIR = {}; HAS = set(); ACTIVE = set(); named = 0
def raw():
    if TEST: return ((os.path.basename(f), open(f, "rb").read()) for f in sorted(glob.glob(ARGS[1] + "/*.jl.gz"), reverse=True)) if len(ARGS) > 1 else iter(())
    return ((k, store.get(k)) for k in sorted((k for k, _ in store.ls("raw/") if k.endswith(".jl.gz")), reverse=True))   # the newest reading of a company stands
def person_id(siren, nom, pren, dob):   # exactly as build_fr.py makes it: the same person record
    if dob and len(dob) >= 7: return person_bid("FR-PERSON:" + " ".join(norm(nom)) + "|" + " ".join(norm(pren)) + "|" + dob[:7]), "name+dob", 0.8
    return person_bid("FR-PERSON-LOCAL:" + siren + "|" + " ".join(norm(nom)) + "|" + " ".join(norm(pren))), "unresolved_local", 0.5
for i, (k, d) in enumerate(raw()):
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        try: r = json.loads(line)
        except ValueError: continue
        siren = (r.get("s") or "").strip()
        if len(siren) != 9 or not siren.isdigit(): continue
        n = int(siren)
        if done[n >> 3] >> (n & 7) & 1: continue
        done[n >> 3] |= 1 << (n & 7); st["companies on the register"] += 1; cb = company_bid("FR-SIREN", siren); ev = {"src": "fr-recherche-entreprises", "seen": r.get("mr") or "", "siren": siren}; got = set()
        for x in r.get("d") or []:
            role = x[3] if x[0] == "pm" else x[4]
            if not partner(role): continue
            if x[0] == "pm":
                o = (x[1] or "").strip()
                if len(o) == 9: f, meth, conf = company_bid("FR-SIREN", o), "official_id", 1.0
                elif clean(x[2]): f, meth, conf = foreign.bid("FR", None, x[2])[0], "country+name", 0.6; W.put("entities", f, {"bid": f, "kind": "company", "name": clean(x[2]), "country": "FR", "identity": "unresolved", "ev": ev})
                else: continue
            else: f, meth, conf = person_id(siren, x[1], x[2], x[3])
            if f in got or f == cb: continue
            got.add(f); link(W, {"from": f, "to": cb, "type": "controls", "role": role, "status": "active", "basis": "source_states", "conf": conf, "method": meth, "ev": ev}); st["partners on the register"] += 1; st["of them companies"] += x[0] == "pm"
        if got: st["companies whose partners the register names"] += 1; REL.pop(n, None); CO.pop(n, None); continue
        if n in REL:
            ACTIVE.add(n); D = {}
            for x in r.get("d") or []:
                if x[0] == "pm":
                    if len((x[1] or "").strip()) == 9: D.setdefault(words(TAILF.sub("", x[2] or "")), set()).add((company_bid("FR-SIREN", x[1].strip()), "same_company+same_name", 0.9))
                    continue
                f, meth, conf = person_id(siren, x[1], x[2], x[3])   # "DUPONT (MARTIN)": the name at birth, then the name in use
                for nom in {x[1] or "", re.sub(r"\([^)]*\)", " ", x[1] or "")}: D.setdefault(words(f"{nom} {x[2] or ''}"), set()).add((f, "same_company+full_name", conf))
            DIR[n] = D
    if i % 200 == 0: print("register files", i, st["companies on the register"], st["companies whose partners the register names"], flush=True)
# ---- what the bulletin alone knows
seen = set()
for s, R in REL.items():
    siren = f"{s:09d}"; b = company_bid("FR-SIREN", siren); cn, form = CO[s]; ev = {"src": "fr-bodacc", "seen": DAY, "url": f"https://www.bodacc.fr/pages/annonces-commerciales/?q={siren}", "record": siren}; st["companies whose partners only the bulletin names"] += 1
    if s not in ACTIVE: W.put("entities", b, no({"bid": b, "kind": "company", "name": cn, "ids": [f"FR-SIREN:{siren}"], "country": "FR", "legal_form": form, "ev": ev})); W.put("ids", b, {"id": f"FR-SIREN:{siren}", "bid": b, "method": "official_id"})
    for k, (role, name, d) in R.items():
        kind, nm = who(name)
        if kind == "person" and (len(norm(nm)) < 2 or len(norm(nm)) > 8 or re.search(r"[():;\"/]|^\W|\d", nm)): st["name not clear, left out"] += 1; continue   # one word alone is as likely a company
        same = DIR.get(s, {}).get(words(nm)) or DIR.get(s, {}).get(k) or ()
        if len(same) == 1: x, meth, conf = next(iter(same)); st["the same record as a director held"] += 1
        elif kind == "company":
            x, meth, conf = foreign.bid("FR", None, nm)[0], "country+name", 0.6
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "company", "name": nm, "country": "FR", "identity": "unresolved", "ev": ev})
        else:
            x, meth, conf = person_bid(f"FR-PERSON-LOCAL:{siren}|BODACC|{k}"), "unresolved_local", 0.5
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "method": meth})
        if x == b: continue
        # a dated notice: not today's position where the company is on today's register without him or her, nor after a departure
        state = "ended" if "partant" in role.lower() else "historic" if s in ACTIVE else "stated_on_date"; st["bulletin partners, " + state] += 1; st["bulletin partners that are companies"] += kind == "company"
        link(W, {"from": x, "to": b, "type": "controls", "role": role, "as_of": d, "status": state, "basis": "source_states", "conf": conf, "method": meth, "ev": {**ev, "as_of": d}})
if not TEST and (st["companies whose partners the register names"] < 700_000 or st["companies whose partners only the bulletin names"] < 100_000): raise SystemExit(f"too few companies read, nothing written: {dict(st)}")
W.close(dict(st)); print(dict(st))
