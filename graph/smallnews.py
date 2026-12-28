"""World news tied to every company we hold, not only to the well-known ones (build_cases.py does those).
find <job> <jobs>: reads its share of the stored news (src/news, src/news_x) and keeps each headline that accuses an organisation which the headline itself names: an organisation the news feed heard and whose name of two words or more stands in the headline, or a name followed by its legal form (Ltd, GmbH, S.p.A. and so on).
Output src/names/smallnews/find/NN.jl.gz: [name key, language, day, headline, address, publisher, countries, issues, legal form seen]. Prints counts only. Which company it is, and whether two publishers bear it out, is decided afterwards.
match <job> <jobs>: reads every record we hold and keeps the companies whose cleaned name is one of those names (at least two publishers wrote it). One-person businesses are never looked at. Output src/names/smallnews/match/NN.jl.gz: [name key, country, record, name, build, held in a register, closed].
write: ties a name to a company only when it is the one company of that name in the country the article is about, keeps what two publishers bear out, and writes the layer smallcases-v1 in the shape of cases-v1. Each case says it was matched by name."""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
from news_lang import nf, issues
from news_rules import judge
from build_news_title import headline
from case_match import tok, cut, stem, nospace, accused, NOTCO, VAGUE, NOTONE, TOWN, WORDS, FORMS, COMMON
LEGAL = re.compile(r"(?<!\w)((?:[A-ZÀ-ÞŁŚŻŹĆ0-9&][\w&'’.-]*\s+){1,6}?)(Ltd|Limited|LLC|Inc|Corp|Corporation|PLC|plc|LLP|Pty Ltd|Pte Ltd|Pvt Ltd|Private Limited|GmbH|AG|KG|SE|S\.?p\.?A|S\.?r\.?l|SRL|S\.?A|SAS|SARL|B\.?V|N\.?V|A/S|ApS|AB|Oy|Oyj|ASA|S\.L|SL|Ltda|S\.A\.S|Sp\. z o\.o|Kft|Zrt|d\.o\.o|a\.s|s\.r\.o|Tbk|Bhd|Sdn Bhd|A\.Ş|AŞ)\b\.?")
norm_ = lambda s: " ".join(stem(x) for x in cut(tok(nf(s))))
PLAIN = {x for k in ("place", "w") for x in WORDS.get(k, ())} if isinstance(WORDS, dict) else set()
def good(k): t = k.split(); return len(t) >= 2 and len(k) >= 7 and len(t) <= 7 and not k.replace(" ", "").isdigit() and k not in VAGUE and k not in NOTONE and not TOWN.search(k) and not NOTCO.search(k) and k not in PLAIN and not all(x in PLAIN for x in t)
def day(k):
    x = "/news_x/" in k; st, out, seen = collections.Counter(), [], set()
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        try: a = json.loads(line)
        except ValueError: continue
        st["articles"] += 1; lang = a.get("lang") if x else "eng"; h = headline(a)
        if not h or (h, a["source"]) in seen or not issues(h, lang): continue
        seen.add((h, a["source"])); st["accusing headlines"] += 1; flat = " " + " ".join(stem(y) for y in tok(nf(h))) + " "; C = {}
        for m in LEGAL.finditer(h):
            q = norm_(m[1])
            if q and len(q) >= 4 and not NOTCO.search(q): C[q] = m[2]
        for o in a.get("orgs") or ():
            q = norm_(o)
            if q not in C and good(q) and f" {q} " in flat: C[q] = None
        for q in [q for q in C if any(q != r and f" {q} " in f" {r} " for r in C)]: C.pop(q)      # the longest name wins
        if not C or len(C) > 4: continue
        for q, form in C.items():
            I = accused(h, lang, q)
            if I and lang == "eng" and not judge(" ".join(norm(h)), " ".join(norm(q)))[0]: I = []
            if I: out.append([q, lang, a["date"], h[:240], a["url"], a["source"], a["countries_fips"][:6], sorted(I), form]); st["kept"] += 1; st["kept with its legal form"] += bool(form)
    return out, st
if __name__ == "__main__" and sys.argv[1] == "find":
    j, n = int(sys.argv[2]), int(sys.argv[3]); K = sorted(k for p in ("src/news/", "src/news_x/") for k, _ in store.ls(p) if k.endswith(".jl.gz"))[j::n]; st, O, t0 = collections.Counter(), [], time.time(); print("files", len(K), flush=True)
    with get_context("fork").Pool(4, maxtasksperchild=40) as pool:
        for i, (o, s) in enumerate(pool.imap_unordered(day, K, chunksize=2)):
            O += o; st.update(s)
            if i % 100 == 99: print(i + 1, dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)
    store.put(f"src/names/smallnews/find/{j:02d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in O).encode(), 6)); print("DONE", dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)

def tails(q, form):   # "cbi books pune buildtech" + Ltd: the name may start later
    t = q.split(); return [" ".join(t[i:]) for i in range(1, len(t) - 1)] if form and len(t) > 2 else []
def found():
    P = collections.defaultdict(set)
    for k, _ in store.ls("src/names/smallnews/find/"):
        for l in gzip.decompress(store.get(k)).decode().split("\n"):
            if l:
                r = json.loads(l)
                for q in [r[0], *tails(r[0], r[8])]: P[q].add(r[5])
    return {q for q, p in P.items() if len(p) > 1}
def fined():   # the companies named in the actions of regulators, prosecutors and development banks (build_justice.py), for build_fined.py
    return {q for q in (norm_(json.loads(l)[2]) for l in gzip.decompress(store.get("src/watchlists/justice.jl.gz")).decode().split("\n") if l) if len(q) >= 3}
SHUT = re.compile(r"(?i)^(removed|struck|dissol|ended|closed|deregist|cancel|terminat|inactive|expired|withdrawn|revoked|forfeit|merged|liquidated|amalgamated|annulled|not active)")
def holds(i):
    out, st = [], collections.Counter()
    for b in BUILDS:
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else ():
            if '"kind":"company"' not in line and '"kind": "company"' not in line or '"one_person":true' in line: continue
            try: e = json.loads(line)
            except ValueError: continue
            if e.get("kind") != "company" or e.get("one_person"): continue
            st["companies read"] += 1; got = set()
            for f in ("name", "name_en", "trading_name"):
                n = e.get(f)
                if not n or not isinstance(n, str) or len(n) < 5: continue
                t = tok(nf(n))
                if len(t) > 14: continue
                q = " ".join(stem(x) for x in cut(t))
                if q in NEED and q not in got: got.add(q); out.append([q, str(e.get("country") or "")[:2].upper(), e["bid"], n[:160], b, int(e.get("identity") != "unresolved" and not e.get("historic")), int(bool(e.get("ended")) or bool(SHUT.match(str(e.get("status") or ""))))])
    st["kept"] = len(out); return out, st
if __name__ == "__main__" and sys.argv[1] == "match":
    j, n = int(sys.argv[2]), int(sys.argv[3]); t0 = time.time(); WHAT = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else "smallnews"; NEED = found() if WHAT == "smallnews" else fined(); SOLO = re.compile(r"^(br-one-|(?:au|ru|ua|cz|sk|ro|dk)-one-|[a-z]{2}-trader-|udyam-|named$|resolve-)")
    BUILDS = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3 and not SOLO.match(k.split("/")[2])}); st, O = collections.Counter(), []; print("names wanted", len(NEED), "builds", len(BUILDS), flush=True)
    with get_context("fork").Pool(4, maxtasksperchild=4) as pool:
        for i, (o, s) in enumerate(pool.imap_unordered(holds, list(range(NS))[j::n])): O += o; st.update(s); print(i + 1, dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)
    store.put(f"src/names/{WHAT}/match/{j:02d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in O).encode(), 6)); print("DONE", dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)

FIPS = dict(x.split(":") for x in """AF:AF AL:AL AG:DZ AN:AD AO:AO AR:AR AM:AM AS:AU AU:AT AJ:AZ BF:BS BA:BH BG:BD BB:BB BO:BY BE:BE BH:BZ BN:BJ BD:BM BT:BT BL:BO BK:BA BC:BW BR:BR BX:BN BU:BG UV:BF BM:MM BY:BI CB:KH CM:CM CA:CA CV:CV CJ:KY CT:CF CD:TD CI:CL CH:CN CO:CO CN:KM CF:CG CG:CD CS:CR IV:CI HR:HR CU:CU CY:CY EZ:CZ DA:DK DJ:DJ DO:DM DR:DO EC:EC EG:EG ES:SV EK:GQ ER:ER EN:EE ET:ET FJ:FJ FI:FI FR:FR GB:GA GA:GM GG:GE GM:DE GH:GH GI:GI GR:GR GJ:GD GT:GT GK:GG GV:GN PU:GW GY:GY HA:HT HO:HN HK:HK HU:HU
IC:IS IN:IN ID:ID IR:IR IZ:IQ EI:IE IM:IM IS:IL IT:IT JM:JM JA:JP JE:JE JO:JO KZ:KZ KE:KE KN:KP KS:KR KV:XK KU:KW KG:KG LA:LA LG:LV LE:LB LT:LS LI:LR LY:LY LS:LI LH:LT LU:LU MC:MO MK:MK MA:MG MI:MW MY:MY MV:MV ML:ML MT:MT MR:MR MP:MU MX:MX MD:MD MN:MC MG:MN MJ:ME MO:MA MZ:MZ WA:NA NP:NP NL:NL NZ:NZ NU:NI NG:NE NI:NG NO:NO MU:OM PK:PK PM:PA PP:PG PA:PY PE:PE RP:PH PL:PL PO:PT QA:QA RO:RO RS:RU RW:RW SA:SA SG:SN RI:RS SE:SC SL:SL SN:SG LO:SK SI:SI BP:SB SO:SO SF:ZA OD:SS SP:ES
CE:LK SU:SD NS:SR WZ:SZ SW:SE SZ:CH SY:SY TW:TW TI:TJ TZ:TZ TH:TH TO:TG TD:TT TS:TN TU:TR TX:TM UG:UG UP:UA AE:AE UK:GB US:US UY:UY UZ:UZ VE:VE VM:VN VI:VG YM:YE ZA:ZM ZI:ZW""".split())
TLD = {"uk": "GB", "ie": "IE", "au": "AU", "nz": "NZ", "ca": "CA", "in": "IN", "za": "ZA", "ng": "NG", "ke": "KE", "gh": "GH", "my": "MY", "sg": "SG", "ph": "PH", "pk": "PK", "bd": "BD", "lk": "LK", "de": "DE", "at": "AT", "ch": "CH", "fr": "FR", "be": "BE", "nl": "NL", "it": "IT", "es": "ES", "pt": "PT", "br": "BR", "mx": "MX", "ar": "AR", "cl": "CL", "pe": "PE", "pl": "PL", "cz": "CZ", "sk": "SK", "hu": "HU", "ro": "RO", "bg": "BG", "gr": "GR", "tr": "TR", "ua": "UA", "ru": "RU", "rs": "RS", "hr": "HR", "si": "SI", "dk": "DK", "se": "SE", "no": "NO", "fi": "FI", "ee": "EE", "lv": "LV", "lt": "LT", "jp": "JP", "kr": "KR", "tw": "TW", "hk": "HK", "cn": "CN", "id": "ID", "th": "TH", "vn": "VN", "il": "IL"}
def plain_name(q):   # "technology solutions", "must be", "national rail": everyday words, not a name of one company
    from wordfreq import zipf_frequency as z
    return all(len(x) < 3 or x.isdigit() or z(x, "en") >= 3.4 for x in q.split())
AFTER = re.compile(r"^\W*(?:[\w.&'-]+\W+){0,4}?(?:was |is |has been |were |to be |to pay|pays?|paid|agrees|settles?|must|faces?|facing|accused|charged|guilty|convicted|sentenced|fined|penali[sz]ed|sued|under (?:\w+ )?(?:investigation|probe|scrutiny)|raided|hit (?:by|with)|hacked|breach|data|ransomware|cyber|recalls?|recalled|products?|brand|files? for|filed for|bankrupt\w*|insolven\w*|collapse|administration|liquidation|wound up|fraud|scam|scandal|probe|investigat\w*|case|lawsuit|chief|ceo|boss|executives?|directors?|president|manager|staff|workers?|employees?|strike|launch strike|over )", re.I)
BEFORE = re.compile(r"(?:\bfin(?:e|es|ed|ing)\b|penalt\w*|sanction\w*|charg\w+|sue[sd]?\b|suing|lawsuits?|suit|action|case|complaints?|probe[sd]?|investigat\w+|raid\w*|arrest\w*|accus\w+|against|convict\w*|orders?|bans?|bars?|recall\w*|breach\w*|hack\w*|attack\w*|bankrupt\w*|insolven\w*|insolvenz\w*|fraud|scam|embezzl\w*|jail\w*|strike|crackdown|slaps?|imposes?|former|ex)\b(?:\W+[\w.&'-]+){0,7}\W*$", re.I)
NOTIT = re.compile(r"(?i)workshop|partnership|to mitigate|to fight|recovery services|report sheds|joins with|resigns? |defends|questions |helps?|study|webinar|\breveals\b|sheds light|market research|demand for|how to|awareness|warns? (?:of|about)|launches? .{0,20}lawsuit|sues |files .{0,30}lawsuit against|completes|denies|reaffirm|not guilty|spoofed|zero tolerance|identifies|survey|what is |accusing |files .{0,40}\brico\b|files national lawsuit|anleihegl|artikel dgap|untersuchungs?ergebnis|behandlung gegen|says no |concerns? over|phone scam|scam calls|investigators report|file[s]? class action|anuncia demanda|cleared of|acquit|dismiss")
def against(h, lang, q):   # the headline says something was done to the company or by it, not that it speaks, studies, warns or sues
    f = " " + " ".join(stem(y) for y in tok(nf(h))) + " "; i = f.find(f" {q} ")
    if i < 0: return False
    b, a = f[:i], f[i + len(q) + 1:]
    if re.search(r"(?:sued|brought|filed|launched|accused|alleged) by (?:the )?$", b): return False   # the one bringing the case
    if NOTIT.search(h) and not re.search(r"(?i)\bfin(?:e|es|ed)\b|penalt|guilty|convict", h): return False
    if lang != "eng": return bool(re.search(r"(?i)bu(?:ss|ß)geld|ermittl|anklage|verurteilt|insolven|staatsanwalt|razzia|strafe|amend[ăa]t|amend[eé]|faliment|insolv|perchezi|condamn|enqu[eê]te|proc[eè]s|faillite|liquidation|redressement|gr[eè]ve|multa|sanci|investiga|demanda|quiebra|concurso|huelga|condena|indaga|inchiesta|fallimento|sciopero|sequestr|штраф|банкрот|уголов|дело|обыск|b[ií]rs[aá]g|ceza|soru[sş]turma|kar[aă]|denda|pailit|korupsi|falência|falencia|greve|kazn|steč|istrag", h))
    return bool(AFTER.search(a) or BEFORE.search(b))
LAWYERS = re.compile(r"\blaw\b|\blawyers?\b|attorneys?|\blegal\b|solicitors|advocates|barristers|whistleblower|\bllp\b|committee|commission|\bparty\b|\bagency\b|\bbureau\b|\bcentre for\b|\bcenter for\b|\bcenters? for\b|\bislands\b|\bservices administration\b|association|society|federation|\bunion\b|\bproject\b|\bcampaign\b")
FORMOF = [("ltd", r"\b(ltd|limited|pvt|pte|pty|bhd)\b"), ("inc", r"\b(inc|incorporated|corp|corporation)\b"), ("llc", r"\bl\.?l\.?c\b"), ("plc", r"\bp\.?l\.?c\b"), ("gmbh", r"\bgmbh\b"), ("ag", r"\bag\b"), ("bv", r"\bb\.?v\b"), ("nv", r"\bn\.?v\b"), ("srl", r"\bs\.?r\.?l\b"), ("spa", r"\bs\.?p\.?a\b"), ("sa", r"\bs\.?a\b"), ("sas", r"\bs\.?a\.?s\b"), ("ab", r"\bab\b"), ("as", r"\ba/?s\b")]
NOTTHESE = {"hindenburg research", "kylie jenner", "sauder schelkopf", "automotives", "oat solutions", "terravest industries", "nirav modi", "montgomery ponder", "harwood feffer", "infiniti research", "manolete partners", "one square advisory services"}   # accusers, law firms, researchers, a person's name: read by eye on 28 December 2026
def forms(n): n = f" {str(n or '').lower()} "; return {k for k, r in FORMOF if re.search(r, n)}
def decide(rows, match, canon=None, st=None, known=frozenset()):
    """rows: what find kept; match: what match kept. Returns {record: [(date, issues, lang, headline, url, publisher, fips, name key)]} and {record: (name, country, key)}."""
    from case_match import GIVEN
    st = st if st is not None else collections.Counter(); C = collections.defaultdict(lambda: collections.defaultdict(dict)); lead = (lambda b: canon.get(b, b)) if canon else (lambda b: b)
    for q, cc, b, nm, bld, reg, shut in match:
        if reg and cc: x = C[q][cc].setdefault(lead(b), [nm, 0, 0]); x[1] += not shut; x[2] += 1
    ONE = {}
    for q, D in C.items():
        for cc, L in D.items():
            live = [b for b, x in L.items() if x[1]] or list(L)
            if len(live) == 1: ONE[(q, cc)] = (live[0], L[live[0]][0])
    E, N = collections.defaultdict(list), {}
    for r in rows:
        q0, lang, d, h, url, src, fips, I, form = r; st["accusing headlines"] += 1; hit = None
        W = {FIPS.get(x) for x in fips} - {None}; T = TLD.get(src.rsplit(".", 1)[-1]) if src.rsplit(".", 1)[-1] != "com" else None
        for q in [q0, *tails(q0, form)]:
            if q not in C: continue
            t = q.split()
            if len(t) < 2 and (not form or q != q0 or plain_name(q)) or len(t) == 2 and t[0] in GIVEN and not form: st["a name too short or a person's"] += 1; break
            if LAWYERS.search(q) or LAWYERS.search(f"{q} {form or ''}".lower()): st["a law firm: it brings cases, it is not accused"] += 1; break
            if q in NOTTHESE: st["read by eye and left out"] += 1; break
            if q in known: st["a well-known company: build_cases.py reads it"] += 1; break
            if plain_name(q) and not form: st["ordinary words, no legal form in the headline"] += 1; break
            S = {(q, c) for c in W if (q, c) in ONE}
            if len(S) > 1 and T: S = {x for x in S if x[1] == T} or S
            if len(S) > 1: st["one in each of two countries"] += 1; break
            if not S: st["name shared, or company not in the article's country"] += 1; break
            nm1 = ONE[next(iter(S))][1]; f1, f2 = forms(form), forms(nm1)
            if not (f1 or f2 or re.search(r"(?i)\b(?:bank|group|corp\w*|company|co|plc|holdings?|airlines?|industries)\b|公司|株式会社|회사", nm1)): st["the record's own name carries no legal form"] += 1; break
            if q != q0 and len(q) < 9: st["a piece of a longer name"] += 1; break
            if f1 and f2 and not f1 & f2: st["another legal form in the headline"] += 1; break   # "Curatis AG" is not Curatis GmbH
            if re.search(r"(?i)\bholdings?\b|\bbranch\b|\b(?:uk|usa|deutschland|france|italia|espana|india|nigeria)\b", nm1) and not re.search(r"(?i)\bholdings?\b|\bbranch\b|\b(?:uk|usa|deutschland|france|italia|espana|india|nigeria)\b", h): st["a local arm or holding of the name, not the company itself"] += 1; break
            if len(W) > 2 and T != next(iter(S))[1]: st["article about several countries"] += 1; break
            hit = (q, *ONE[next(iter(S))], next(iter(S))[1]); break
        else:
            if not hit: st["no company of that name held"] += 1
        if hit and not against(h, lang, hit[0]): st["the company speaks, studies, warns or sues"] += 1; continue
        if hit: q, b, nm, cc = hit; E[b].append((d, I, lang, h, url, src, fips[:4], q)); N[b] = (nm, cc, q); st["headline tied to one company"] += 1
    return E, N

if __name__ == "__main__" and sys.argv[1] == "write":
    import datetime, groups
    from case_match import confirmed, stories
    from news_lang import ISSUES, STAGE
    from build_news_title import headline as _h
    rd = lambda p: [json.loads(l) for k, _ in store.ls(p) for l in gzip.decompress(store.get(k)).decode().split("\n") if l]
    F, M = rd("src/names/smallnews/find/"), rd("src/names/smallnews/match/"); wk = json.loads(gzip.decompress(store.get("src/names/wikidata.json.gz"))); known = {norm_(n[1]) for r in wk.values() for n in r["n"]}; known |= {" ".join(k.split()[:2]) for k in known if len(k.split()) > 2}
    st, canon = collections.Counter(), groups.load(); E, N = decide(F, M, canon, st, known); print(dict(st), "companies named", len(E), flush=True); assert len(F) > 200_000 and len(M) > 100_000, "too little was read"
    iso = lambda s: f"{s[:4]}-{s[4:6]}-{s[6:]}"; STG = ["reported", "investigation", "court_case", "criminal_action", "penalty"]; w = Writer("smallcases-v1", ["links"]); same = lambda h: re.sub(r"\W", "", h.lower()); got, rows = set(), []
    for b, A in E.items():
        for c in stories(confirmed(A)):
            A_ = c["a"]; pubs = {x[5] for x in A_}
            if len(pubs) < 2 or len(pubs) < 3 and len({same(x[3]) for x in A_}) < 2: st["one publisher, or one text printed twice: left out"] += 1; continue
            K = [x for x in A_ if c["key"] in x[1]] or A_; lead = max(K, key=lambda x: (x[8] * (1.5 if x[2] == "eng" else 1), len(x[1]))); S = {}
            for x in A_:
                for i in x[1]:
                    if i in STAGE: S.setdefault(STAGE[i], x[0])
            stage = max(S, key=STG.index) if S else "reported"; langs = collections.Counter(x[2] for x in A_); ev, us = [], set()
            for x in [lead] + A_[:3] + A_[-3:]:
                if x[4] not in us and x[5] not in {e["publisher"] for e in ev}: us.add(x[4]); ev.append({"date": iso(x[0]), "language": x[2], "headline": x[3], "publisher": x[5], "url": x[4]})
            fam, plain = ISSUES.get(c["key"], ("legal_action", "Legal action")); nm, cc, q = N[b]; got.add(b); st["cases"] += 1; st["case_" + c["key"]] += 1; st["country_" + cc] += 1; rows.append([nm, cc, c["key"], len(pubs), lead[3]])
            w.put("links", b, {"from": b, "to": b, "type": "event", "event": "conduct_case", "issue": c["key"], "issue_name": plain, "categories": [fam], "headline": lead[3], "headline_language": lead[2], "stage": stage, "stages": {k: iso(v) for k, v in S.items()}, "from_date": iso(A_[0][0]), "last_date": iso(A_[-1][0]), "articles": len(A_), "publishers": len(pubs), "languages": len(langs), "language_list": [l for l, _ in langs.most_common(8)],
                "countries": [x for x, _ in collections.Counter(z for y in A_ for z in y[6]).most_common(6)], "sources": ev[:6], "status": "reported", "matched_by": f"name: the only company called this that we hold in {cc}", "basis": "buckingham_infers", "conf": 0.7, "q": 2 if len(pubs) >= 3 else 0, "ev": {"src": "gdelt-gkg", "url": lead[4], "publisher": lead[5]}})
    st["COMPANIES"] = len(got); store.put("src/names/smallnews/check.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in rows).encode(), 6)); print(dict(st), flush=True); w.close(dict(st))
