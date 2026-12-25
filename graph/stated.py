"""Who owns or controls a listed company, as the authority that listed it says in its own published reasons (EU Council, UK Foreign Office, Swiss SECO, UN).
Only a statement about the listed party itself, only the words of ownership or control, and only where the owner named is itself a listed party whose name fits one party alone.
Every statement keeps the sentence it came from, so a reader can check it. Nothing is worked out: what is not said is not written."""
import collections, re, unicodedata
FORM = set("LTD LIMITED INC LLC LLP PLC CO COMPANY CORP CORPORATION SA SAS SARL SAL AG GMBH BV NV SRL SPA AS OY AB JSC PJSC OJSC CJSC OOO OAO ZAO PAO AO TOV PRIVATE PUBLIC OPEN CLOSED JOINT STOCK LIABILITY RESPONSIBILITY UNITARY ENTERPRISE ENTERPRISES STATE FEDERAL THE OF AND FOR GROUP HOLDING HOLDINGS".split())
WEAK = set("BANK TRADING INTERNATIONAL GENERAL INDUSTRIES INDUSTRIAL SERVICES SHIPPING ORGANIZATION ORGANISATION FOUNDATION MINISTRY DEFENCE DEFENSE GOVERNMENT NATIONAL CENTRAL RUSSIA RUSSIAN IRAN IRANIAN SYRIA SYRIAN BELARUS FEDERATION REPUBLIC INVESTMENT ENERGY OIL GAS PETROLEUM ENGINEERING TECHNOLOGY RESEARCH CENTRE CENTER INSTITUTE PLANT FACTORY FUND".split())
flat = lambda n: re.sub(r"[^A-Z0-9]+", " ", "".join(ch for ch in unicodedata.normalize("NFKD", str(n or "").replace("ı", "i").replace("’", "").replace("'", "")) if not unicodedata.combining(ch)).upper()).split()
core = lambda n: tuple(w for w in flat(n) if w not in FORM)
UP = re.compile(r"\b(?:(?P<sub>(?:wholly[- ]owned |fully[- ]owned |majority[- ]owned |\d+ ?% )?(?:subsidiary|subsidiaries|affiliate|branch|division) of)|(?P<own>(?:(?:wholly|fully|majority|partly|partially|jointly|directly|indirectly|ultimately|\d+(?:[.,]\d+)? ?(?:%|per ?cent)|and|or|,|entirely|beneficially) ?)*[- ]?owned (?:(?:and|or|and/or|,|/|directly|indirectly|\(directly or indirectly\)|in part|in full|jointly) ?)*(?:controlled |operated |run |managed )?by)|(?P<con>(?:is|are|was|being|directly|indirectly|ultimately|,|entity|company) controlled (?:directly |indirectly |or |, )*by)|(?P<bel>belongs to|belonging to)|(?P<part>is (?:a |an )?(?:integral |key |structural |constituent )?part of))\b\s*", re.I)
DOWN = re.compile(r"\b(?:(?:is|as|the|was|,|and|a|an|sole|majority|main|principal|beneficial|ultimate|co-?|largest|controlling|registered) )?(?:(?P<owner>(?:sole |majority |main |principal |beneficial |ultimate beneficial |ultimate |largest |controlling |registered |co-?|part )*(?:owner|shareholder|proprietor)s? (?:and [a-z ,-]{2,40}? )?(?:of|in))|(?P<owns>(?:owns|controls|owns and controls|owns or controls|holds a (?:majority|controlling) (?:stake|share) in|owns \d+(?:[.,]\d+)? ?(?:%|per ?cent) of(?: the shares (?:of|in))?)))\b\s*", re.I)
PAST = re.compile(r"\b(former|formerly|previously|until|used to|ex-|no longer|was (?:the )?(?:owner|owned|a subsidiary|the majority)|were owned|had been|sold)\b", re.I)
PRON = {"IT", "THE", "THIS", "COMPANY", "ENTITY", "WHICH", "AND", "IS", "A", "AN", "SUBSIDIARY", "HE", "SHE", "ALSO", "BANK", "FIRM", "IS", "BUSINESS", "FULLY", "WHOLLY", "DIRECTLY", "INDIRECTLY", "ENTIRELY", "AS", "OF", "SAID", "HAS", "BEEN", "WAS", "MAJORITY", "IN", "THAT", "FRONT", "SHELL", "SISTER", "HOLDING", "OFFSHORE", "INCORPORATED", "BASED", "REGISTERED", "STATE", "LIBYAN", "IRANIAN", "RUSSIAN", "SYRIAN", "BELARUSIAN", "TEHRAN", "IRISL", "BVI", "IOM", "OIL", "GAS", "THEREFORE", "MOREOVER", "FURTHERMORE", "ALMOST", "PARTLY", "KNOWN", "SHIPPING", "TRADING"}
SHORT = re.compile(r"\(([A-Z][A-Za-z]{2,7}[A-Z0-9]|[A-Z]{3,9})\)"); ORDER = ("EU", "UK-FCDO", "CH-SECO", "UN", "OFAC-SDN")   # the same list first, then the others in this order
def initials(n): return "".join(w[0] for w in re.sub(r"\(.*?\)", " ", str(n)).replace("“", " ").split() if w[:1].isalpha() and w.lower() not in ("of", "and", "the", "for", "in")).upper()
NOT = FORM | set("DPRK DRC USA UAE USSR ROK PRC CAR LNG BVI IRAN SYRIA CUBA TASS PMC SOE UAV".split()); OWNER = collections.defaultdict(set)
def shorts(n):   # a short name in brackets that is made of the name's own first letters, or is a word of its own
    t = initials(n); return [a.upper() for a in SHORT.findall(str(n)) if a.upper() not in NOT and a[:1].upper() in t]
def index(rows):   # name -> the listed parties that carry it; a name several unrelated parties carry is no use
    N = collections.defaultdict(set); OWNER.clear()
    for r in rows:
        for n in [r["name"], *(r.get("aliases") or [])]:
            for a in shorts(n) if r["type"] == "entity" else (): N[(a,)].add((r["list"], r["uid"])); n == r["name"] and OWNER[a].add((r["list"], r["uid"]))   # "Islamic Republic of Iran Shipping Lines (IRISL)"
            k = core(n)
            if k and (len(k) > 1 or len(k[0]) >= 4 and r["type"] == "entity") and not all(w in WEAK for w in k): N[k].add((r["list"], r["uid"]))
            f = tuple(flat(n))
            if r["type"] == "individual" and 2 <= len(f) <= 4:   # one list writes the family name first, its own sentences write it last
                for g in {(f[1], f[0]), (f[0], f[-1]), (f[1], f[2], f[0]) if len(f) > 2 else (f[1], f[0])}: N[g].add((r["list"], r["uid"]))
            if f and f != k and len(f) > 1 and not all(w in WEAK or w in FORM for w in f): N[f].add((r["list"], r["uid"]))
    return N
TITLE = set("MR MRS MS DR PROF GENERAL COLONEL MAJOR SHEIKH HIS HER THE A AN ITS SO CALLED LISTED EU UN UNION DESIGNATED SANCTIONED STATE OWNED CONTROLLED SAID IRANIAN RUSSIAN SYRIAN BELARUSIAN NORTH KOREAN LIBYAN COMPANY JOINT STOCK LIMITED LIABILITY PUBLIC OPEN CLOSED CORPORATION CONCERN BUSINESSMAN BUSINESSPERSON".split())
def words(t):   # each word with: was it written with a capital, does a comma or bracket stand before it
    out = []
    for m in re.finditer(r"([,;:()\[\]]?)\s*[“\"«‘]*([^\W_][\w’'./&-]*)", t):
        for k, w in enumerate(flat(m.group(2))): out.append((w, m.group(2)[:1].isupper() or m.group(2)[:1].isdigit(), bool(m.group(1)) and not k))
    return out
def named(text, N, lst, most=14, far=5):   # the listed party named at the start of these words: the longest name wins, and nothing named may be stepped over or cut short
    T = words(text)[:22]; W = [w for w, _, _ in T]
    for st in range(0, min(far, len(W))):
        for ln in range(min(most, len(W) - st), 0, -1):
            w = tuple(W[st:st + ln]); k = tuple(x for x in w if x not in FORM)
            hit = N.get(w) or (N.get(k) if k else None)
            if not hit or w[0] in FORM and N.get(tuple(W[st + 1:st + ln])) == hit: continue
            if ln == 1 and not T[st][1]: continue
            nx = T[st + ln] if st + ln < len(T) else None
            if nx and not nx[2] and (nx[1] and nx[0] not in FORM and nx[0] not in ("AND", "OR", "IN", "SINCE") or re.match(r"(FINANCIER|AGENT|AFFILIATE|LEADER|MEMBER|OFFICIAL|FRONT|SUBSIDIAR|COMMANDER|MINISTER|PRESIDENT|LINKED|BACKED|SHAREHOLDER|CONTROLLED|OWNED|LISTED|AIDE|OPERATIVE|FACILITATOR)", nx[0])): continue
            for q in (lst, *ORDER):
                H = {h for h in hit if h[0] == q}
                if len(H) > 1 and ln == 1: H = {h for h in OWNER.get(w[0], ()) if h[0] == q} or H   # the party whose own name carries the short form
                if len(H) == 1: return next(iter(H)), st, ln
                if H: return None, st, ln
        if T[st][1] and W[st] not in TITLE: return None, st, 0
    return None, 0, 0
def split(t): return [s.strip() for s in re.split(r"(?<=[.;!?])\s+(?=[A-Z(“\"])|[\r\n]+|(?<=\))\.\s", " ".join(str(t or "").replace("\r", "\n").split("  "))) if len(s.strip()) > 8]
def read(rows, texts, parents=None):
    """rows: the listings. texts: {(list, uid): text}. Gives [((list, uid) of the company, (list, uid) of the owner, role, sentence)]."""
    N = index(rows); R = {(r["list"], r["uid"]): r for r in rows}; out = {}
    for key, t in texts.items():
        r = R.get(key)
        if not r or r["type"] == "vessel": continue
        me = {core(n) for n in [r["name"], *(r.get("aliases") or [])]} - {()}; ent = r["type"] == "entity"; mine = {w for k in me for w in k if len(w) > 2} | ({x for n in [r["name"], *(r.get("aliases") or [])] for x in [initials(n), *shorts(n)] if len(x) >= 3 and x not in NOT} if ent else set())
        for s in split(t):
            for m in UP.finditer(s) if r["type"] == "entity" else ():
                before = s[:m.start()]; W = flat(before)
                if PAST.search(before[-40:]) or PAST.search(m.group(0)): continue
                tail = re.split(r"\b(?:which|that|who|and is|and has|, a |, an |, the |;)\b", before)[-1]; T = flat(tail)   # the words the statement is about
                lead = re.match(r"\s*as an? (?:[a-z-]+ ){0,3}$", before, re.I)   # "As a subsidiary of X, Y is ...": the statement is about Y
                if lead and not any(w in mine for w in flat(s[m.end():].partition(",")[2])[:8]): continue
                about = lead or W and (any(w in mine for w in W) if len(flat(tail)) == len(W) else any(w in mine for w in T)) or len(W) <= 6 and all(w in PRON or w in mine for w in W)
                if not about or re.search(r"\b(?:its|whose|their|his|through|including|namely|such as|via|companies|entities)\b", tail[-60:], re.I): continue
                after = re.split(r"(?<=[a-z\d)])[;.](?:\s|$)|\bwhich\b|\bwho\b|\band (?:is|has|was|produces|operates|supplies|manufactures|its)\b", s[m.end():])[0]; f, st, ln = named(after, N, key[0])
                if f and f != key and (f[0] == key[0] or not any(core(R[f]["name"]) == k for k in me)): out.setdefault((key, f), ("Subsidiary of" if m.group("sub") or m.group("part") or m.group("bel") else "Owned by" if m.group("own") else "Controlled by", s))
            for m in DOWN.finditer(s):
                before = s[:m.start()]; tail = re.split(r"\b(?:which|that|whose|whom|where|through|because|while|whereas)\b|;", before)[-1]; W = flat(tail)   # only the clause the words stand in
                caps = [flat(x)[0] for x in re.findall(r"[^\W\d_][\w’'-]+", tail) if x[0].isupper() and flat(x)]; hits = [i for i, x in enumerate(caps) if x in mine]
                if not ent and len(set(caps[i] for i in hits)) == 1 and any(caps[j] not in mine and caps[j] not in PRON for i in hits for j in (i - 1, i + 1) if 0 <= j < len(caps)): continue   # a relative of the same family name
                if tail != before and not any(w in mine for w in W) or re.match(r"\s*(?:the |a |an )?(?:trade ?mark|brand|right|vessel|ship|website|domain)", s[m.end():], re.I): continue
                if PAST.search(before[-60:]) or not (any(w in mine for w in W) or len(W) <= 8 and (not W or W[0] in PRON) and not re.search(r"\b(?:whose|its|by)\b", before, re.I)): continue
                if re.search(r"\b(?:by|with|to|whose|from|son|wife|brother|daughter|husband|father)\b[^,]*$", before[-70:], re.I): continue
                f, st, ln = named(re.split(r"(?<=[a-z\d)])[;.](?:\s|$)|\bwhich\b", s[m.end():])[0], N, key[0])
                if f and f != key and R[f]["type"] == "entity": out.setdefault((f, key), ("Owned by" if m.group("owner") or re.search("own|hold", m.group(0), re.I) else "Controlled by", s))
    for key, P in (parents or {}).items():   # the list's own field "Parent company": a name, not a sentence
        for p in sorted(P) if key in R else ():
            for x in [p, *re.split(r"[;/]| \(", p)]:
                f, st, ln = named(x, N, key[0], far=1)
                if f and f != key and ln >= len(flat(x)) - 1: out.setdefault((key, f), ("Parent company", f"Parent company: {p}")); break
    return [(a, b, how, " ".join(s.split())[:400]) for (a, b), (how, s) in out.items()]
