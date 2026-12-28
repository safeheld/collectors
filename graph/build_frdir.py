"""frdir-v1: who last ran the French companies that the register no longer answers for: mostly closed companies, and a few open ones whose managers it leaves out. The official bulletin of civil and commercial notices (BODACC A and B, DILA, 2008 on, Licence Ouverte 2.0,
https://echanges.dila.gouv.fr/OPENDATA/BODACC/) prints a company's managers when it is formed and when they change. Taken: the managers of the newest notice that names any (manager, chair, managing director, board), never auditors, and never somebody the notice says has left.
Each link says the day of that notice; for a closed company it is marked "recorded", not "active". The companies stand in fr-full-v1 under the same SIREN. Read with the same parts as build_fr_partners.py. Not kept: addresses, birth names, traders in their own name. Prints counts only.
Usage: build_frdir.py | build_frdir.py test <folder of .taz files>"""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); s = open(os.path.join(H, "build_fr_partners.py")).read(); cut = "CO, REL = {}, {}"; assert s.count(cut) == 1; exec(compile(s[:s.index(cut)], "build_fr_partners", "exec"), globals())
BOSS = re.compile(r"(?i)pr[ée]sident|g[ée]rant|directeur|directrice|administrat|directoire|surveillance|dirigeant"); NOT = re.compile(r"(?i)commissaire|contr[ôo]leur|liquidat|repr[ée]sentant permanent|judiciaire|provisoire|mandataire|partant|sortant|ancien|d[ée]missionnaire"); LEFT = re.compile(r"(?i)(d[ée]part|d[ée]mission|cessation|fin de fonctions?|ancien(ne)?|n'est plus|r[ée]vocation)[^.;:]{0,18}$")
def managers(text):
    t = clean(text); M = list(SPLIT.finditer(t)); out = []
    for i, m in enumerate(M):
        role = clean(m.group(1)).rstrip(" :"); name = t[m.end(1):M[i + 1].start(1) if i + 1 < len(M) else len(t)]
        if not BOSS.search(role) or NOT.search(role) or LEFT.search(t[:m.start(1)]): continue
        name = CUT.split(name)[0].strip(" ;,."); name = re.sub(r"(?i)[\s.;,]*(en fonction .*|modification\b.*|nomination\b.*|d[ée]part\b.*)$", "", re.sub(r"\s*\([^)]*$", "", name)).strip(" ;,."); role = re.sub(r"(?i)^(nomination|modification) (de la |du |de l'|d'un )", "", role); role = role[:1].upper() + role[1:]
        if 2 < len(name) < 120 and not re.search(r"\d{3}", name): out.append((sys.intern(role[:80]), name))
    return out[:12]
CO, REL = {}, {}   # by SIREN: name and form; day of the newest notice that names managers, and who they are
for f, b in daily():
    st["daily files"] += 1; b = plain(b, f)
    if b is None: continue
    with tarfile.open(fileobj=io.BytesIO(b), mode="r:") as t:
        for m in t:
            if not m.name.endswith(".xml"): continue
            x = t.extractfile(m).read(); e = re.match(rb'<\?xml[^>]*encoding="([^"]+)"', x); enc = e.group(1).decode() if e else "utf-8"; day = day_of(x)
            for a in AVIS.finditer(x):
                st["notices"] += 1
                if b"dministration" not in a.group() or b"personneMorale" not in a.group(): continue
                try: el = ET.fromstring(f'<?xml version="1.0" encoding="{enc}"?>'.encode() + a.group())
                except ET.ParseError: st["notice not readable"] += 1; continue
                for p in el.iter("personne"):
                    pm = p.find(".//personneMorale")
                    if pm is None: continue
                    n = re.sub(r"\D", "", next((y.text for y in pm.iter() if y.tag in ("numeroIdentification", "numeroIdentificationRCS") and y.text), "") or next((y.text for y in p.iter() if y.tag in ("numeroIdentification", "numeroIdentificationRCS") and y.text), "")); adm = next((y.text for y in p.iter("administration") if y.text), None)
                    if len(n) != 9 or not adm: continue
                    n = int(n)
                    if n in REL and REL[n][0] > day: continue
                    P = managers(adm)
                    if P: REL[n] = (day, tuple(P)); CO[n] = (clean(next((y.text for y in pm.iter("denomination") if y.text), "")), sys.intern(clean(next((y.text for y in pm.iter("formeJuridique") if y.text), "")))); st["notices that name managers"] += 1
print("the bulletin is read", dict(st), "companies", len(REL), flush=True)
OPEN = set()
if not TEST:
    for k in sorted((k for k, _ in store.ls("raw/") if k.endswith(".jl.gz")), reverse=True):
        for line in gzip.decompress(store.get(k)).decode().split("\n"):
            try: r = json.loads(line)
            except ValueError: continue
            q = (r.get("s") or "").strip()
            if len(q) != 9 or not q.isdigit(): continue
            q = int(q); OPEN.add(q) if q in REL or q in OPEN else None
            if r.get("d") and q in REL: del REL[q]; CO.pop(q, None); st["companies whose managers the register names"] += 1
W = writer("frdir-v1")
for n, (day, P) in REL.items():
    siren = f"{n:09d}"; b = company_bid("FR-SIREN", siren); cn, form = CO[n]; ev = {"src": "fr-bodacc", "seen": DAY, "url": f"https://www.bodacc.fr/pages/annonces-commerciales/?q={siren}", "record": siren}; st["companies"] += 1; got = set(); live = n in OPEN
    if cn: W.put("entities", b, no({"bid": b, "kind": "company", "name": cn, "ids": [f"FR-SIREN:{siren}"], "country": "FR", "legal_form": form or None, "historic": None if live else True, "ev": ev})); W.put("ids", b, {"id": f"FR-SIREN:{siren}", "bid": b, "method": "official_id"})
    for role, name in P:
        kind, nm = who(name)
        if len(norm(nm)) < (2 if kind == "person" else 1): continue
        if kind == "company": x = foreign.bid("FR", None, nm)[0]; W.put("entities", x, {"bid": x, "kind": "company", "name": nm, "country": "FR", "identity": "unresolved", "ev": ev}); meth, cf = "country+name", 0.6
        else: x = person_bid(f"FR-PERSON-LOCAL:{siren}|{words(nm)}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "method": "unresolved_local"}); meth, cf = "unresolved_local", 0.5
        if x in got or x == b: continue
        got.add(x); st["a person" if kind == "person" else "a firm"] += 1; link(W, {"from": x, "to": b, "type": "officer_of", "role": role, "as_of": day or None, "status": "active" if live else "recorded", "basis": "source_states", "conf": cf, "method": meth, "ev": ev})
    st["companies with a person"] += any(who(nm_)[0] == "person" for _, nm_ in P)
if not TEST and st["companies"] < 400_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
