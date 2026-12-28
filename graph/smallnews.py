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
    return all(len(x) < 3 or x.isdigit() or z(x, "en") >= 3.9 for x in q.split())
def decide(rows, match, canon=None, st=None):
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
            if len(t) < 2 and not form or len(t) == 2 and t[0] in GIVEN and not form: st["a name too short or a person's"] += 1; break
            if plain_name(q) and not form: st["ordinary words, no legal form in the headline"] += 1; break
            S = {(q, c) for c in W if (q, c) in ONE}
            if len(S) > 1 and T: S = {x for x in S if x[1] == T} or S
            if len(S) > 1: st["one in each of two countries"] += 1; break
            if not S: st["name shared, or company not in the article's country"] += 1; break
            hit = (q, *ONE[next(iter(S))], next(iter(S))[1]); break
        else:
            if not hit: st["no company of that name held"] += 1
        if hit: q, b, nm, cc = hit; E[b].append((d, I, lang, h, url, src, fips[:4], q)); N[b] = (nm, cc, q); st["headline tied to one company"] += 1
    return E, N
