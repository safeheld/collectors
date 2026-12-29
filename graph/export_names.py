"""exposure-export-names-v1: which registered company each party on the US export lists is (Entity List and Military End-User List, Bureau of Industry and Security, Department of Commerce).
Those two lists print a name and an address and no official number, so nothing on them can be tied to a register by number. A party is tied here only where exactly one registered company in its country carries the same legal name
(the main name or any alias, read by legalname.py; Russian and neighbouring names also by one spelling of their letters), and, where both the list and the register give a town, the towns agree. Two companies of the name: no tie.
A company that ended before the party was listed, or was formed after it, is not a candidate. Parties that are not the name of a firm (people, bare addresses) are never tied by name.
The link is of a type of its own, named_on_export_list, never sanctioned_as: it says "same name, same country, to confirm", as the service does for every warning matched by name. Prints counts only.
Usage: export_names.py [count]   (count: nothing is saved)"""
import collections, gzip, json, os, re, sys, time, unicodedata, urllib.request
from functools import lru_cache
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; from legalname import legal, words, other_script; from firmname import firm; from foreign import usable, num as plain
BUILD = "exposure-export-names-v1"; LISTS = {"Entity List": "US-EL", "Military End User": "US-MEU"}; st = collections.Counter()
EAST = {"RU", "BY", "UA", "KZ", "KG", "UZ", "AM", "GE", "AZ", "MD", "TJ", "TM"}   # names written in more than one Latin spelling
WHOLE = {"RU", "GB", "UA", "EE", "LV", "LT", "NO", "FI", "SE", "DK", "CZ", "SK", "FR", "SG", "IN", "RO", "PL", "CH", "TW", "BR", "AU", "MD", "GE", "CY"}   # the whole register is held; elsewhere only the companies some official source names, and "the only one" is worth less
STATE = {"HK", "SG", "MO"}   # the town is the whole territory: it proves nothing
SKIP = re.compile(r"^(us|resolve|exposure|sanctions|accounts|cases|news|notices|address|contracts|licences|leifacts|failed|places|pdlorg|catm|coshops|krshops|mxshops|ukfood|fsq|udyam|wdlead|wdnames|cfpb|labour|epaorgs|ocds|fmcsa|nppes|irs|fl-|ny|.*-one-|.*trader|.*-trade-|icij|pep|chg|krreps|plantown|vehmakers|ffi)")
CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґўәғқңөұүһ", "a b v g d e e zh z i i k l m n o p r s t u f kh ts ch sh shch _ y _ e yu ya i i e g u a g k n o u u kh".replace("_", "").split(" ")))
HAN = re.compile(r"[\u4e00-\u9fff]+")
def latin(s):   # Cyrillic letters written out; anything else in another script stays and is not compared
    s = str(s or ""); return "".join((lambda y: y.upper() if ch.isupper() else y)(CYR[ch.lower()]) if ch.lower() in CYR else ch for ch in s) if re.search(r"[\u0400-\u04ff]", s) else s
FOLD = [(re.compile(a), b) for a, b in (("SHCH|SCH", "SH"), ("KH", "H"), ("ZH", "J"), ("T[SZ]|CZ", "C"), ("PH", "F"), ("W", "V"), ("KS", "X"), ("CK", "K"), (r"[YJ][OE]", "E"), (r"[YJ]([AU])", r"I\1"), (r"[YJ](?![AEOU])", "I"), (r"(?<=[A-Z]{2})([A-Z])\1+|([A-Z])\2+(?=[A-Z]{3})", r"\1\2"))]
@lru_cache(300_000)
def fold(w):   # one spelling for a Russian word however it was put into Latin letters
    w = w.replace("ZH", "J#") if "ZH" in w else w
    for r, b in FOLD:
        if "#" in w and b == "I": r = re.compile(r.pattern.replace("(?![AEOU])", "(?![AEOU#])"))
        w = r.sub(b, w)
    return w.replace("#", "")
fs = lambda s: " ".join(fold(x) for x in words(re.sub(r"['`’ʼ\"“”«»]", lambda m: "" if m.group() in "'`’ʼ" else " ", latin(s))))
RU_FORMS = [("LLC", ["Obshchestvo s ogranichennoi otvetstvennostyu", "Limited Liability Company", "OOO", "O O O", "LLC", "L L C", "Co Ltd", "Company Limited", "Ltd", "Limited", "TOV", "Tovarystvo z obmezhenoyu vidpovidalnistyu", "ODO", "TOO", "Tovarishchestvo s ogranichennoi otvetstvennostyu"]),
            ("JSC", [f"{a}{b}" for a in ("", "Zakrytoe ", "Otkrytoe ", "Publichnoe ", "Nepublichnoe ", "Pryvatne ", "Publichne ") for b in ("Aktsionernoe obshchestvo", "Aktsionerne tovarystvo")] + [f"{a}Joint Stock Company" for a in ("", "Public ", "Open ", "Closed ", "Private ", "Non public ")] + ["AO", "OAO", "ZAO", "PAO", "NAO", "JSC", "OJSC", "CJSC", "PJSC", "PrJSC", "PAT", "PrAT", "AT", "J S C"]),
            ("FGUP", ["Federalnoe gosudarstvennoe unitarnoe predpriyatie", "Federal State Unitary Enterprise", "FGUP", "FSUE"]), ("FGBU", ["Federalnoe gosudarstvennoe byudzhetnoe uchrezhdenie", "Federal State Budgetary Institution", "FGBU", "FSBI"])]
ONE = {" ".join(fold(x) for x in words(v)): f for f, V in RU_FORMS for v in V}; ALT = "|".join(re.escape(x) for x in sorted(ONE, key=len, reverse=True)); RS, RE_ = re.compile(rf"^({ALT})(?= )"), re.compile(rf"(?<= )({ALT})$")
def stem(c, n):
    """(the name without its legal form, the form), read the same way on both sides"""
    if c not in EAST: return legal(c, n)
    if other_script(latin(n)): return None, None
    s, f = fs(n), None
    for _ in range(4):
        m = RS.match(s) or RE_.search(s)
        if not m: break
        f = f or ONE[m[1]]; s = (s[m.end():] if m.start() == 0 else s[:m.start()]).strip()
    if not f: s, f = legal(c, s)
    return (s or None), f
long_ = lambda s: max(s.split(), key=len)
EXO = {"MOSCOW": "MOSKVA", "ST PETERSBURG": "SANKT PETERBURG", "SAINT PETERSBURG": "SANKT PETERBURG", "SAINT PETERSBERG": "SANKT PETERBURG", "ST PETERSBERG": "SANKT PETERBURG", "KIEV": "KYIV", "NICOSIA": "LEFKOSIA", "PRAGUE": "PRAHA", "VIENNA": "WIEN", "MUNICH": "MUNCHEN", "COPENHAGEN": "KOBENHAVN", "WARSAW": "WARSZAWA", "BUCHAREST": "BUCURESTI", "ROSTOV ON DON": "ROSTOV NA DONU", "NIZHNY NOVGOROD": "NIZHNIY NOVGOROD"}
def squash(s):   # a place, without spaces, one spelling
    s = str(s or "")
    if HAN.search(s):
        from pypinyin import lazy_pinyin
        s = HAN.sub(lambda m: " " + "".join(lazy_pinyin(m.group())) + " ", s)
    w = " ".join(words(latin(s))); w = re.sub(r"\b(" + "|".join(EXO) + r")\b", lambda m: EXO[m[1]], w); return "".join(fold(x) for x in w.split())
def town_says(c, T, Z, place, code):   # True: the towns agree; False: they do not; None: one side gives none
    if c in STATE: return None
    if code and any(z[:3] == code[:3] for z in Z) and c in ("RU", "BY", "UA", "CN", "DE", "FR"): return True
    if not T or len(place) < 4 or HAN.search(place): return None
    if c == "CN" and re.fullmatch(r"[a-zA-Z]*(QU|XIAN)", place): return None   # only the district is on record
    return any(t in place for t in T)
def day(x):
    x = str(x or ""); m = re.match(r"(\d{4})(?:-(\d\d)-(\d\d))?", x) or None
    if m: return f"{m[1]}-{m[2] or '12'}-{m[3] or '31'}"
    m = re.match(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", x); return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else None
GONE = re.compile(r"dissol|closed|ceased|struck|removed|no longer|inactive|liquidat|ended|cancel|terminat|deregist", re.I)
NEED, WANT, NUMS, NUMC = {}, set(), set(), {}   # country -> the longest word of every stem looked for; records asked for by their number; the numbers other lists print, (country, number)
TOK = re.compile(r"[A-Z0-9]+")
def look(t):   # one file of one build: the registered companies that carry a wanted name
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"kind":"company"' not in line and '"kind": "company"' not in line: continue
        m = re.search(r'"country": ?"([A-Z]{2})', line); c = m and m[1]
        if c not in NEED or '"one_person":true' in line: continue
        if c not in EAST and line.isascii() and not line[8:27] in WANT and (NEED[c] | NUMC.get(c, set())).isdisjoint(TOK.findall(line.upper())): continue   # most lines end here, before they are read in full
        e = json.loads(line)
        if e.get("one_person") or (e.get("country") or "")[:2] != c: continue
        S = [str(x) for x in e.get("ids") or []]; own = any(x.startswith((c + "-", "LEI:")) for x in S)
        kind = 1 if own or b == "znames-v1" or b == "cnlisted-v1" and e.get("tickers") else 2 if e.get("identity") == "unresolved" and usable(e.get("reg_no")) else 0   # 1: on a register; 2: known only from an owner's entry in another register, with its number at home
        no = [n for n in {plain(x.split(":", 1)[-1]) for x in S if not x.startswith("LEI:")} if (c, n) in NUMS] if kind == 1 else []
        if not kind and e["bid"] not in WANT: continue
        if e.get("alias") and e["alias"] != "en": continue   # trading and earlier names are not the legal name
        N = {e.get("name"), e.get("name_full"), e.get("name_local"), None if e.get("name_en_by") else e.get("name_en")} - {None, ""}; hit = {}
        for n in N:
            if not (NEED[c] & set((fs(n) if c in EAST else " ".join(words(n))).split())): continue
            k, f = stem(c, n)
            if k and long_(k) in NEED[c]: hit[(k, f)] = 1
        if not hit and not no and e["bid"] not in WANT: continue
        end = day(e.get("ended") or e.get("dissolved")); gone = bool(end) or bool(GONE.search(str(e.get("status") or "")))
        out.append((kind, c, e["bid"], list(hit), squash(" ".join(str(e.get(q) or "") for q in ("address", "city", "region"))), re.sub(r"\D", "", str(e.get("postcode") or "")) or (re.match(r"(\d{6})\b", str(e.get("address") or "")) or [0, ""])[1], gone, end, no, day(e.get("founded"))))
    return out
def parties():   # the two lists as published, with the towns
    J = json.loads(urllib.request.urlopen(urllib.request.Request("https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.json", headers={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}), timeout=600).read())["results"]; P = {}
    for r in J:
        l = next((v for k, v in LISTS.items() if (r.get("source") or "").startswith(k)), None)
        if not l: continue
        uid = r.get("id") or r.get("entity_number") or r.get("name"); A = r.get("addresses") or []; C = sorted({(a.get("country") or "").upper()[:2] for a in A} - {""}); names = [r.get("name") or "", *[a for a in r.get("alt_names") or [] if a][:30]]
        P[company_bid("SANCTION", f"{l}:{uid}")] = {"list": l, "names": names, "countries": C, "since": str(r.get("start_date") or "")[:10] or None,
            "towns": {c: ({t for t in (squash(a.get("city")) for a in A if (a.get("country") or "").upper()[:2] == c) if len(t) >= 4}, {re.sub(r"\D", "", str(a.get("postal_code") or "")) for a in A if (a.get("country") or "").upper()[:2] == c} - {""}) for c in C}}
    return P
ORG = set("ELECTRONICS ELECTRONIC BUREAU ENTERPRISE ENTERPRISES CENTER CENTRE TRADING ENGINEERING PLANT PLANTS RESEARCH OPENLAB PRODUCTION FZE FZC FZCO BHD AIRLINES AIRWAYS AVIATION AEROSPACE LABORATORY LABORATORIES FACTORY ACADEMY COMPLEX COMMERCIAL LOGISTICS SHIPPING SHIPYARD MICROELECTRONICS SEMICONDUCTOR SUPERCOMPUTING CORP COMBINE ASSOCIATION FOUNDATION EXPORT IMPORT MINISTRY MACHINERY INSTRUMENTS COMPONENTS CLOUD".split())   # words no person is called by
is_firm = lambda c, n: bool(stem(c, n)[1]) or firm(latin(n)) or len(words(n)) > 1 and bool(ORG & set(words(n)))
def main():
    dry = "count" in sys.argv; P = parties(); held = {}; other = collections.defaultdict(set); tied0 = set(); numbered = {}
    with get_context("fork").Pool(4) as pool:
        for L in pool.imap_unordered(listing, range(NS), chunksize=4):
            for e in L["E"]: held[e["bid"]] = e
            for f, t, l in L["L"]: numbered.setdefault(t, set()).add(f)
    P = {b: p for b, p in P.items() if b in held}; print("parties on the two lists today and in the graph", len(P), dict(collections.Counter(p["list"] for p in P.values())), "in the graph", dict(collections.Counter(e["list"] for e in held.values() if e["list"] in LISTS.values())), flush=True)
    where = lambda p: p["countries"][0] if len(p["countries"]) == 1 else "several" if p["countries"] else "none"
    tied0 = {b for b in P if b in numbered}; todo = {}
    for b, p in P.items():
        if re.match(r"address \d+$", p["names"][0], re.I): st["parties that are only an address"] += 1; continue
        K = {}
        for q, n in enumerate(p["names"]):
            for c in p["countries"]:
                if c == "US" or not is_firm(c, n): continue
                k, f = stem(c, n)
                if k and len(k.replace(" ", "")) >= 4: K.setdefault((c, k, f), q == 0)
        if not K: st["parties whose name is not that of a firm: left alone"] += 1; continue
        todo[b] = K
    for K in todo.values():
        for c, k, f in K: NEED.setdefault(c, set()).add(long_(k))
    # the same party on another government list that prints its number: the Treasury's, the United Kingdom's, the European Union's
    for t, F in numbered.items():
        e = held.get(t)
        if not e or e["list"] in LISTS.values() or e.get("subject_type") != "entity": continue
        for c in e.get("countries") or []:
            if c not in NEED: continue
            for n in [e["name"], *(e.get("aliases") or [])]:
                k, f = stem(c, n)
                if k and is_firm(c, n): other[(c, k)].add((f, frozenset(F), frozenset((x[:2], plain(x[3:])) for x in e.get("regs") or [])))
    for K in todo.values():
        for c, k, f in K:
            for _, F, N in other.get((c, k), ()): WANT.update(F); NUMS.update(N)
    for c, n in NUMS: NUMC.setdefault(c, set()).add(n)
    import groups; canon = groups.load(); lead = lambda b: canon.get(b, b)
    B = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3}); B = [b for b in B if not SKIP.match(b)]; print("parties to look for", len(todo), "countries", len(NEED), "builds read", len(B), flush=True)
    REC, IX = collections.defaultdict(list), collections.defaultdict(lambda: collections.defaultdict(set)); by = collections.Counter(); OF = collections.defaultdict(set)
    with get_context("fork").Pool(int(os.environ.get("AT_ONCE", "4")), maxtasksperchild=64) as pool:
        for j, r in enumerate(pool.imap_unordered(look, [(b, i) for b in B for i in range(NS)], chunksize=4)):
            for kind, c, bid, H, place, code, gone, end, no, born in r:
                x = lead(bid); REC[x].append((place, code, gone, end, bid, kind, born)); by[(kind, c)] += 1
                for n in no: OF[(c, n)].add(x)
                if kind:
                    for k, f in H: IX[(c, k)][kind].add((f, x))
            if j % 5120 == 5119: print("files", j + 1, "of", len(B) * NS, "records with a wanted name", sum(by.values()), flush=True)
    def alive(x, since):   # a company that ended before the party was listed, or was formed after it, is not the party
        B_ = [r[6] for r in REC.get(x, ()) if r[5] and r[6]]
        if since and B_ and min(B_) > since: return False
        R = [r for r in REC.get(x, ()) if r[5] or r[2]]; ends = [r[3] for r in R if r[2]]
        return not (R and ends and all(r[2] for r in R) and since and all(e and e < since for e in ends))
    def dead(x): R = REC.get(x, ()); return bool(R) and all(r[2] for r in R)
    def pick(O, f, whole_name):   # those that carry the name: the same legal form, or no form given on one side
        S = {x for g, x in O if g == f}
        if S and f: return S | {x for g, x in O if g is None}
        return {x for g, x in O if f is None or g is None and whole_name}   # a register that states no form: only where the name is long enough to stand alone
    def numbered_as(G):   # the companies other lists mean by the numbers they print: the register's own records where it holds the number, else the bare numbers, one group for each party
        reg = {x for _, F, N in G for x in {lead(y) for y in F if any(q[5] == 1 for q in REC.get(lead(y), ()))} | {x for n in N for x in OF.get(n, ())}}
        if reg: return reg, True
        P_ = []
        for _, F, N in G:
            F = set(F)
            for q in [q for q in P_ if q & F]: F |= q; P_.remove(q)
            P_.append(F)
        return {lead(min(q)) for q in P_}, False
    W = None if dry else Writer(BUILD, ["links"]); before, after, all_ = (collections.Counter() for _ in range(3)); how = collections.Counter(); firms = set()
    if W: W.allow_shrink = True
    for b, p in P.items():
        all_[(p["list"], where(p))] += 1; before[(p["list"], where(p))] += b in tied0
        if b in tied0: after[(p["list"], where(p))] += 1; continue
        if b not in todo: continue
        got, many, C = {}, 0, {}
        for (c, k, f), main_ in todo[b].items():
            H = IX.get((c, k), {}); one = {x for x in pick(H.get(1, ()), f, len(k) >= 12) if alive(x, p["since"])}; tier = 1
            if not one: one = {x for x in pick(H.get(2, ()), f, len(k) >= 12) if alive(x, p["since"])}; tier = 2
            if len(one) > 1: many += 1; continue
            for x in one: got.setdefault(x, (c, k, tier)); 
            for q in other.get((c, k), ()):
                if q[0] is None or f is None or q[0] == f: C[q] = (c, k)
        L, sure = numbered_as(C)
        if many: how["no tie: two or more companies carry the name"] += 1; how["  of these, another government list prints the number of one company of the name"] += len(L) == 1; continue
        if not got and len(L) == 1: got = {next(iter(L)): (*next(iter(C.values())), 3)}
        elif got and L and not L & set(got) and (sure or any(c in WHOLE for c, _, _ in got.values())): how["no tie: another government list gives another company"] += 1; continue
        if not got: how["no tie: no registered company of the name is held"] += 1; continue
        if len(got) > 1: how["no tie: its names lead to different companies"] += 1; continue
        x, (c, k, tier) = next(iter(got.items()))
        if dead(x): how["no tie: the only company of the name has ended"] += 1; continue
        T, Z = p["towns"].get(c, (set(), set())); says = [town_says(c, T, Z, r[0], r[1]) for r in REC.get(x, ())]; ok = True if True in says else False if False in says else None
        if ok is False: how["no tie: the towns differ"] += 1; continue
        if ok is None and " " not in k: how["no tie: a name of one word and no town to compare"] += 1; continue
        agreed = tier != 3 and sure and x in L; meth = {1: "country+legal_name_unique", 2: "country+legal_name_unique_among_foreign_owners", 3: "country+legal_name_of_a_numbered_listing"}[tier] + ("+town" if ok else "") + ("+number_on_another_list" if agreed else ""); conf = round((.04 if agreed else 0) + {1: .8, 2: .7, 3: .8}[tier] + (.05 if ok else -.05) - (0 if c in WHOLE else .05), 2)
        how["tied: " + meth] += 1; after[(p["list"], where(p))] += 1; firms.add(x)
        # the record that carries the name is named, on a register before anywhere else
        R = sorted(REC.get(x, ()), key=lambda r: (r[5] != 1, r[5] != 2, r[4])); cb = R[0][4] if R else sorted(y for _, F, _ in C for y in F if lead(y) == x)[0]
        if W:
            l = {"from": cb, "to": b, "type": "named_on_export_list", "list": p["list"], "listed_on": p["since"], "basis": "buckingham_infers", "state": "to_confirm", "conf": conf, "method": meth, "country": c, "town_agrees": ok, "says": "Same legal name and country as a party on the list. The list prints no registration number: confirm it is the same company.", "ev": {"src": "sanctions-" + p["list"].lower(), "seen": time.strftime("%Y-%m-%d")}}
            W.put("links", cb, l); W.put("links", b, l)
    print({k: v for k, v in st.items()}); print(json.dumps(dict(how.most_common()), indent=1)); print("different companies", len(firms))
    for l in LISTS.values():
        T = [k for k in all_ if k[0] == l]; print(f"{l}: parties {sum(all_[k] for k in T)}, tied before {sum(before[k] for k in T)}, tied after {sum(after[k] for k in T)}")
        for k in sorted(T, key=lambda k: -all_[k]): print(f"  {k[1]:8} {all_[k]:5} before {before[k]:4} after {after[k]:4}")
    if W: W.close({"parties": sum(all_.values()), "tied_before": sum(before.values()), "tied": sum(after.values()), "companies": len(firms), **{k.strip(): v for k, v in how.items()}})
def listing(i):   # the listings as held, and which are tied to a company by number
    r = lambda k: (json.loads(x) for x in gzip.decompress(store.get(f"src/graph/sanctions-v1/{k}/{i:03d}.jl.gz") or gzip.compress(b"")).decode().split("\n") if x)
    return {"E": [e for e in r("entities") if e["list"] in LISTS.values() or e.get("regs")], "L": [(l["from"], l["to"], l["list"]) for l in r("links") if l.get("type") == "sanctioned_as" and l.get("from")]}
if __name__ == "__main__": main()
