"""Which company a name given by Norway's Council on Ethics is. Used by resolve_conduct.py.
The Council writes about LISTED companies, by the short English name the stock market uses ("JBS SA", "PTT PCL"), and seldom says the country. So: the name without its legal form is compared with every name a holder of a global ID (LEI) carries, and the one company is taken
in this order: its shares or bonds are traded and the form is the same; it is the only traded one; the form is the same and nobody else has the name; it is the only holder of the name. Names of today come before names of the past ("Cairn Energy Plc" is Capricorn Energy PLC). Words in brackets on
the LEI record stay part of the name ("Barrick Gold (Holdings) Limited" is not Barrick Gold Corporation). A form that only one country uses says the country (SpA, Bhd, PCL, Tbk, BM, SAE). Companies without an LEI are looked up in the registers we hold that write English names.
Two or more that fit equally: no join."""
import re
from legalname import words, other_script
PHRASE = [(r"PUBLIC COMPANY LIMITED|PUBLIC CO LTD", "PCL"), (r"PUBLIC LIMITED COMPANY", "PLC"), (r"SPOLKA AKCYJNA|SOCIEDAD ANONIMA|SOCIEDADE ANONIMA|SOCIETE ANONYME", "SA"), (r"SOCIETA PER AZIONI|SP A", "SPA"), (r"AKTIENGESELLSCHAFT", "AG"), (r"SAB DE CV", "SAB")]
SAME = {"INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO", "LIMITED": "LTD", "BERHAD": "BHD", "BHR": "BHD", "OJSC": "PJSC", "OAO": "PJSC", "PAO": "PJSC"}
FORM = set("INC CORP CO LTD PLC BHD SA ASA AG NV SE TBK PT PCL SPA AB AS SAA SAB SAE CV MMC PJSC JSC BM KK KD".split()); SMALL = {"THE", "AND", "OF"}
WORD = {"INT": "INTERNATIONAL", "INTL": "INTERNATIONAL", "CIA": "COMPANIA", "HOLDING": "HOLDINGS", "HOLDNINGS": "HOLDINGS", "TELECOMMUNICATION": "TELECOMMUNICATIONS"}
ONLY = {"SPA": "IT", "BHD": "MY", "PCL": "TH", "TBK": "ID", "BM": "IL", "SAE": "EG", "SAB": "MX", "SAA": "PE", "MMC": "RU"}   # a form one country alone uses
# The Council's spelling or the company's name of that time, and the name the same legal company carries on its LEI record today. Read one by one on 29 December 2026. Six renamings rest on general knowledge, because the LEI record does not print the old name: EADS, Finmeccanica, Total, Wal-Mart Stores, Daewoo International and the 2022 split of Posco. A successor that is another legal company is never put here.
ALSO = {"EADS": "Airbus SE", "Finmeccanica Sp.A": "Leonardo SpA", "Total SA": "TotalEnergies SE", "Wal-Mart Stores Inc": "Walmart Inc", "DRD Gold Ltd": "DRDGOLD Ltd", "Petroleo Brasileiro SA": "Petroleo Brasileiro SA Petrobras", "Centrais Electricas Brasileiras SA (Eletrobras)": "Centrais Eletricas Brasileiras SA Eletrobras",
        "Schwitzer-Mauduit Int. Inc": "Schweitzer-Mauduit International Inc", "Mativ Inc": "Mativ Holdings Inc", "Daewoo Int. Corp": "POSCO International Corporation", "Daewoo International Corporation": "POSCO International Corporation", "Posco": "POSCO Holdings Inc",
        "British American Tobacco BHD": "British American Tobacco (Malaysia) Bhd", "Universal Corp VA": "Universal Corporation", "Honeywell International Corp": "Honeywell International Inc", "Petroleos Mexicanos": "Petroleos Mexicanos EPE", "United Technologies": "United Technologies Corp", "Luthai Textile Co. Ltd": "Lu Thai Textile Co Ltd", "Tianjin Pharmaceutical Da Re Tang Group Corp Ltd": "Jinyaodarentang Group Co Ltd"}   # the last is our own rendering of the Chinese name of the company listed in Shanghai as 600329
def core(n):   # (the name without its form, the forms it carries)
    w, run = [], ""
    for x in words(str(n or "").replace("’", "'")):   # "S.A.B." and "S A B" are one word
        if len(x) == 1 and x.isalpha(): run += x; continue
        if run: w.append(run); run = ""
        w.append(x)
    s = " ".join(w + ([run] if run else [])); s = re.sub(r"\bSA B DE CV\b|\bSABDE CV\b", "SAB", s)
    for a, b in PHRASE: s = re.sub(rf"\b(?:{a})\b", b, s)
    w = [SAME.get(x, x) for x in s.split()]; return " ".join(WORD.get(x, x) for x in w if x not in FORM and x not in SMALL), frozenset(x for x in w if x in FORM)
def asked(n):   # the ways to look a Council name up: as written, then without its brackets
    n = ALSO.get(n, n); out = [core(n)]; b = re.sub(r"\([^)]*\)", " ", n)
    if b != n and core(b) not in out: out.append(core(b))
    return [x for x in out if x[0]]
LAND = {"Universal Corp VA": "US"}   # VA is Virginia
def land(n): return LAND.get(n) or next((ONLY[f] for f in core(ALSO.get(n, n))[1] if f in ONLY), None)
class Holders:   # every LEI holder that bears one of the wanted names
    def __init__(self, names): self.want = {k for n in names for k, _ in asked(n)}; self.now, self.past = {}, {}
    def add(self, lei, names, lands, traded, state):   # names: (name, is it a former one)
        for n, old in names:
            if not n or not n.isascii() and other_script(n): continue
            k, f = core(n)
            if k in self.want: r = (self.past if old else self.now).setdefault(k, {}).setdefault(lei, [set(), lands, traded, state]); r[0] |= f; r.append(f)
def pick(C, k, f, c, places):   # C: record -> [forms, lands, traded, state]; one record, or None (nobody), or False (more than one)
    if c: C = {i: v for i, v in C.items() if c in v[1]}
    f = frozenset("LTD" if x == "BM" else x for x in f)   # B.M. is the Hebrew for Ltd
    live = {i: v for i, v in C.items() if v[3] == "ACTIVE"} or C
    if not live: return None
    eq = lambda v: bool(f) and any(x == f for x in v[4:]); clash = lambda v: bool(f) and bool(v[0]) and not f & v[0]; long = len(k.split()) >= 2
    T = {i for i, v in live.items() if v[2]}; E = {i for i, v in live.items() if eq(v)}
    if len(T & E) == 1: return next(iter(T & E))
    if len(T) == 1 and not clash(live[next(iter(T))]): return next(iter(T))
    if len(E) == 1:
        i = next(iter(E))
        if long or c or len(live) == 1 or live[i][1] & places: return i
    if len(live) == 1 and (long or c):   # untraded: the form must be there too. "Imperial Oil" of Alberta is a partnership, not Imperial Oil Limited
        v = next(iter(live.values()))
        if not f - {"CO"} or f & v[0]: return next(iter(live))
    return False
def find(H, n, places=()):   # (LEI, was it found under a former name)
    c, p, seen = land(n), set(places) | ({"IL"} if "PS" in places else set()), None
    for k, f in asked(n):
        for past, D in ((False, H.now), (True, H.past)):
            r = pick(D.get(k, {}), k, f, c, p)
            if r: return r, past
            if r is False: seen = False
    return seen, False
def register(R, n, places=()):   # R: name -> {record: [forms, lands, listed, state, forms of each name...]} from registers with English names; the same rules
    c, p, seen = land(n), set(places) | ({"IL"} if "PS" in places else set()), None
    for k, f in asked(n):
        r = pick(R.get(k, {}), k, f, c, p)
        if r: return r
        if r is False: seen = False
    return seen
