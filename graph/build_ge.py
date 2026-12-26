"""ge-v1: Georgia's business register: every company, foundation, cooperative, public body and branch, its head, and its partners with the percentage each holds. Source: National Statistics Office of Georgia (Geostat), https://br.geostat.ge , read through the register's own export, one legal form at a time, no account.
Terms (https://www.geostat.ge/en/page/monacemta-gamoyenebis-pirobebi): use, copying and passing on "for any purpose, including commercial and non-commercial use, without restriction", Geostat named.
Private traders (712,045, legal form 30) are left out: the register lists them by their own name and personal number. Never kept: personal numbers, addresses, telephone, e-mail. Names are kept in Georgian (name_local) and put into Latin letters by the state's own table of 2002.
"Active" is Geostat's word for a business that showed activity lately; an inactive one may still be on the register. Prints counts only.   Usage: build_ge.py [test] [numbers of legal forms]"""
import collections, csv, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
A = "https://br-api.geostat.ge/api/"; URL = "https://br.geostat.ge/register_geo/"; st = collections.Counter(); act = collections.Counter(); ev = {"src": "ge-geostat-br", "seen": DAY, "url": URL}
LAT = dict(zip("აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ", "a b g d e v z t i k l m n o p zh r s t u p k gh q sh ch ts dz ts ch kh j h".split()))
def latin(x): return re.sub(r"(^|[\s\-(\"'.,/&])([a-z])", lambda m: m[1] + m[2].upper(), "".join(LAT.get(c, c) for c in x)) if re.search("[ა-ჰ]", x) else x
FORMS = {f["ID"]: f["Legal_Form"] for f in json.loads(curl(A + "legal-forms?lang=en", 120))}; SKIP = {30, 52, 999}   # private traders, diplomats, unknown
SHORT = {"შპს": "LLC", "სს": "JSC", "ააიპ": "non-profit legal person", "სსიპ": "public law body", "ა(ა)იპ": "non-profit legal person", "კს": "LP", "სპს": "general partnership"}; ORGGE = re.compile(r"(^|[\s\"„“])(შპს|სს|ააიპ|ა\(ა\)იპ|სსიპ|კს|სპს|კოოპერატივი|სამინისტრო|მუნიციპალიტეტი|მერია|სააგენტო|ფონდი|კომპანია|ბანკი|ჰოლდინგი|ლიმიტედი?|ლტდ|ინკ|კორპორეიშენი|გმბჰ|ჯგუფი|ასოციაცია|კავშირი|უნივერსიტეტი|ეკლესია|საზოგადოება|სააქციო|სახელმწიფო|ქონების|ეროვნული|ინტერნეშენალ|ინვესტმენტს?|ჰოლდინგს?|ელელსი|პარტნერს|ჯორჯია|კაპიტალი?|ტრეიდინგი?|გრუპი?|დეველოპმენტი?)($|[\s\"„“.,])|\bLLC\b|\bLTD\b|\bINC\b|\bGMBH\b|\bAG\b|\bB\.?V\b|\bLIMITED\b|\bLP\b|\bS\.?A\b|\bFUND\b|[\"„“]", re.I)
SIZE = {"მცირე": "Small", "საშუალო": "Medium", "მსხვილი": "Large"}; W = writer("ge-v1"); seen = set(); NM = {}; rows = []
def key(x): return re.sub(r"[\W_]+", " ", re.sub(r"(^|\s)(შპს|სს|ააიპ|ა\(ა\)იპ|სსიპ|კს|სპს)(?=\s|$)", " ", x.replace('"', " "))).strip().casefold()
def date(x): return x if re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", x or "") else None
def read(f):
    t = json.loads(curl(A + f"documents?lang=en&page=1&limit=1&legalForm={f}", 300))["pagination"]["total"]; n = 0
    for r in csv.DictReader(io.StringIO("".join(curl_lines(A + f"documents/export?legalForm={f}", "utf-8-sig")))): n += 1; yield r
    if abs(n - t) > 20: raise SystemExit(f"{FORMS[f]}: {n} rows, {t} stated: nothing written")
for f in [int(a) for a in ARGS] or [i for i in sorted(FORMS) if i not in SKIP]:
    for r in read(f):
        st["rows read"] += 1; i = re.sub(r"\D", "", r["Legal_Code"] or ""); nm = clean(r["Full_Name"])
        if len(i) != 9 or i in seen: st["no nine-digit number, or twice"] += 1; continue
        if len(nm) < 2: st["no name"] += 1; continue
        seen.add(i); b = company_bid("GE-ID", i); live = clean(r["ISActive"]) == "აქტიური"; web = re.sub(r"^(https?://)?(www\.)?", "", (r["web"] or "").strip().lower()).split("/")[0]; NM.setdefault(key(nm), []).append(i)
        W.put("entities", b, no({"bid": b, "kind": "company", "name": latin(nm), "name_local": nm if latin(nm) != nm else None, "ids": [f"GE-ID:{i}"], "country": "GE", "legal_form": FORMS[f], "status": "Active" if live else "Not active (statistical register)", "founded": date(r["Init_Reg_date"]), "region": latin(clean(r["Region_name"])) or None, "city": latin(clean(r["City_name"])) or None,
            "activity_local": clean(r["Activity_2_Name"]) or None, "activity_code": clean(r["Activity_2_Code"]) or None, "size": SIZE.get(clean(r["Zoma"])), "website": web if re.fullmatch(r"(?!.*(facebook|instagram)\.)[a-z0-9\-.]+\.[a-z]{2,10}", web) else None, "ev": ev})); W.put("ids", b, {"id": f"GE-ID:{i}", "bid": b, "method": "official_id"})
        st["companies and bodies"] += 1; st["active"] += live; act[FORMS[f]] += 1; rows.append((i, b, live, clean(r["Head"]), clean(r["Partner"])))
def who(n, i):   # a partner or head: a company of the register when its name is there once, a company by name, or a person
    k = key(n)
    if ORGGE.search(n) or (k in NM and len(k.split()) == 1):
        if len(NM.get(k, [])) == 1 and NM[k][0] != i: return company_bid("GE-ID", NM[k][0]), "full_legal_name", 0.8, True
        x = company_bid("GE-NAME", k); W.put("entities", x, no({"bid": x, "kind": "company", "name": latin(n), "name_local": n if latin(n) != n else None, "identity": "unresolved", "ev": ev})); return x, "name", 0.5, True
    x = person_bid(f"GE-PERSON-LOCAL:{i}|{k}"); W.put("entities", x, no({"bid": x, "kind": "person", "name": latin(n), "name_local": n if latin(n) != n else None, "method": "unresolved_local"})); return x, "unresolved_local", 0.5, False
for i, b, live, head, partners in rows:
    s = "active" if live else None; got = 0
    for h in {clean(x) for x in re.split(r"\s+/\s+|;", head)} if head else ():
        if len(h) < 4 or " " not in h: continue
        x, m, c, org = who(h, i)
        if x != b: link(W, {"type": "officer_of", "from": x, "to": b, "role": "Head", "status": s, "basis": "source_states", "conf": c, "method": m, "ev": ev}); st["heads named"] += 1; got = 1
    st["with a named head"] += got; own = 0
    for p in re.split(r"\s+/\s+", partners) if partners else ():
        m = re.fullmatch(r"(.+?)\s*-\s*(\d+(?:\.\d+)?)", clean(p)); n, pc = (clean(m[1]), float(m[2])) if m else (clean(p), None); pc = pc if pc and 0 < pc <= 100 else None
        if len(n) < 3: continue
        x, how, c, org = who(n, i)
        if x == b: continue
        big = pc is None or pc >= 25; link(W, {"type": "controls" if big else "holds_shares", "from": x, "to": b, "role": "Partner", "share_pct": pc if big else None, "pct": None if big else pc, "status": s, "basis": "source_states", "conf": c, "method": how, "ev": ev}); own += 1; st["owners named"] += 1; st["owners with a percentage"] += pc is not None; st["owners that are companies"] += org; st["owner companies found in the register"] += how == "full_legal_name"
    st["with a named owner"] += own > 0; st["with a named head or owner"] += got or own > 0
print(act.most_common(), flush=True)
if not TEST and (ARGS or st["companies and bodies"] < 380_000 or st["with a named owner"] < 250_000): raise SystemExit(f"too few, or a trial of some forms: {dict(st)}: nothing written")
W.close(dict(st))
