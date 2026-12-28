"""One way to read a company's name, whichever way it was written: "Balear de Reparto, S.L.", "BALEAR DE REPARTO SL" and "Balear de Reparto Sociedad Limitada" are one name with one legal form.
legal(country, name) gives (the name without its form, the form). Two companies that differ only in their form ("Hartmann GmbH" and "Hartmann GmbH & Co. KG") stay two. Used by resolve_keys.py and every matching step."""
import re, unicodedata
LETTER = str.maketrans({"Ł": "L", "ł": "l", "Ø": "O", "ø": "o", "Đ": "D", "đ": "d", "Ð": "D", "ð": "d", "ı": "i", "ß": "ss", "ẞ": "SS", "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe", "Þ": "TH", "þ": "th", "Ħ": "H", "ħ": "h", "Ə": "E", "ə": "e", "’": "'", "`": "'", "´": "'"})
def words(n):   # letters that carry a stroke or stand for two are written out, never dropped
    s = unicodedata.normalize("NFKD", str(n or "").translate(LETTER)).encode("ascii", "ignore").decode().upper(); return re.sub(r"[^A-Z0-9 ]+", " ", s).split()
def other_script(n):
    n = str(n or ""); return not n.isascii() and any(ch.isalpha() and ord(ch) > 0x24F and not 0x1E00 <= ord(ch) <= 0x1EFF for ch in unicodedata.normalize("NFKC", n))
def script_key(c, n):   # a whole name in another script, legal form included, compared as written
    if not c or not other_script(n): return None
    x = re.sub(r"[\s・.,()«»\"'\-]", "", unicodedata.normalize("NFKC", str(n))).upper().replace("證", "証").replace("髙", "高")
    return f"{c}|={x}" if len(x) >= 6 else None
ES_ = [("SL", r"SOCIEDAD (?:DE RESPONSABILIDAD )?LIMITADA(?: UNIPERSONAL| PROFESIONAL| LABORAL| NUEVA EMPRESA)*|S ?L ?N ?E|S ?L ?[ULP]?(?: UNIPERSONAL| PROFESIONAL| LABORAL)*"), ("SA", r"SOCIEDAD ANONIMA(?: UNIPERSONAL| LABORAL| DEPORTIVA)*|S ?A ?[UL]?(?: UNIPERSONAL)?"), ("COOP", r"S ?(?:OCIEDAD )?COOP(?:ERATIVA)?[A-Z ]{0,12}|S ?C ?C ?L(?: ?P)?"), ("SC", r"SOCIEDAD CIVIL(?: PARTICULAR| PROFESIONAL)?|S ?C ?P"), ("CB", r"C ?B|COMUNIDAD DE BIENES")]
LAT = [("SRL", r"S(?:OCIEDAD|OC)? DE R(?:ESPONSABILIDAD)? ?L(?:IMITADA)?(?: DE C ?V| DE CAPITAL VARIABLE)?|SOCIEDAD (?:COMERCIAL )?DE RESPONSABILIDAD LIMITADA|S ?R ?L(?: ?TDA)?|S ?C ?R ?L(?: ?TDA)?"), ("SAC", r"S(?:OCIEDAD)? ?A(?:NONIMA)? ?C(?:ERRADA)?"), ("SAS", r"S ?A ?S|SOCIEDAD POR ACCIONES SIMPLIFICADA"), ("SPA", r"S ?P ?A|SOCIEDAD POR ACCIONES"),
       ("SA", r"S(?:OCIEDAD|OC)? ?A(?:NONIMA)?(?: ?U(?:NIPERSONAL)?| ?B(?:URSATIL)?| ?P ?I| PROMOTORA DE INVERSION| ?A(?:BIERTA)?)?(?: DE C ?V| DE CAPITAL VARIABLE)?(?: S ?O ?F ?O ?M(?: E ?N ?R| E ?R)?)?"), ("EIRL", r"E ?I ?R ?L|EMPRESA INDIVIDUAL DE RESPONSABILIDAD LIMITADA"), ("LTDA", r"LTDA|LIMITADA|CIA LTDA"), ("AC", r"A ?C|ASOCIACION CIVIL")]
FR_ = [("SAS", r"SOCIETE PAR ACTIONS SIMPLIFIEE(?: UNIPERSONNELLE| A ASSOCIE UNIQUE)?|S ?A ?S ?U?"), ("SARL", r"SOCIETE A RESPONSABILITE LIMITEE(?: UNIPERSONNELLE)?|ENTREPRISE UNIPERSONNELLE A RESPONSABILITE LIMITEE|S ?A ?R ?L|E ?U ?R ?L"), ("SA", r"SOCIETE ANONYME(?: A DIRECTOIRE| A CONSEIL D ADMINISTRATION)?|S ?A"), ("SNC", r"SOCIETE EN NOM COLLECTIF|S ?N ?C"), ("SCI", r"SOCIETE CIVILE IMMOBILIERE|S ?C ?I"), ("SCOP", r"S ?C ?O ?P"), ("SCA", r"S ?C ?A")]
DE_ = [("GMBHCOKG", r"(?:G ?)?(?:G ?M ?B ?H|GESELLSCHAFT MIT BESCHRANKTER HAFTUNG|M ?B ?H)(?: U| UND| AND)? CO(?:MP)?(?: ?K ?G|KG| KOMMANDITGESELLSCHAFT)(?: ?A ?A)?"), ("AGCOKG", r"A ?G(?: U| UND)? CO ?K ?G"), ("SECOKG", r"S ?E(?: U| UND)? CO ?K ?G(?: ?A ?A)?"), ("UGCOKG", r"U ?G(?: HAFTUNGSBESCHRANKT)?(?: U| UND)? CO ?K ?G"),
       ("GMBH", r"GESELLSCHAFT MIT BESCHRANKTER HAFTUNG|GEMEINNUTZIGE GMBH|G ?G ?M ?B ?H|GES ?M ?B ?H|G ?M ?B ?H|M ?B ?H"), ("UG", r"UNTERNEHMERGESELLSCHAFT(?: HAFTUNGSBESCHRANKT)?|U ?G(?: HAFTUNGSBESCHRANKT)?"), ("KGAA", r"K ?G ?A ?A|KOMMANDITGESELLSCHAFT AUF AKTIEN"), ("AG", r"AKTIENGESELLSCHAFT|A ?G"), ("PARTG", r"PART(?:ER(?:SCHAFTS)?)?G(?: ?M ?B ?B)?|PARTNERSCHAFT(?:SGESELLSCHAFT)?(?: M ?B ?B)?"), ("COKG", r"CO ?K ?G"), ("KG", r"KOMMANDITGESELLSCHAFT|K ?G"), ("OHG", r"O ?H ?G|OFFENE HANDELSGESELLSCHAFT"), ("EK", r"E ?K(?: ?F ?[RM])?|EINGETRAGENER? KAUFMANN|E ?U"), ("EV", r"E ?V|EINGETRAGENER VEREIN"), ("EG", r"E ?G|EINGETRAGENE GENOSSENSCHAFT"), ("GBR", r"G ?B ?R|GESELLSCHAFT BURGERLICHEN RECHTS"), ("SE", r"S ?E")]
IT_ = [("SRL", r"SOCIETA A RESPONSABILITA LIMITATA(?: SEMPLIFICATA)?(?: UNIPERSONALE)?|S ?R ?L ?S?(?: UNIPERSONALE| ?U| A SOCIO UNICO| SOCIO UNICO| UNIPERS)?"), ("SPA", r"SOCIETA PER AZIONI|S ?P ?A(?: UNIPERSONALE| A SOCIO UNICO| SOCIO UNICO)?"), ("SCARL", r"S ?C ?A ?R ?L|SOC(?:IETA)? CONS(?:ORTILE)?(?: A ?R ?L)?"), ("COOP", r"SOC(?:IETA)? COOP(?:ERATIVA)?(?: SOC(?:IALE)?)?(?: A ?R ?L)?(?: ONLUS)?|COOP(?:ERATIVA)? SOC(?:IALE)?(?: A ?R ?L)?(?: ONLUS)?|S ?C ?S?(?: ?R ?L)?(?: ONLUS)?"), ("SNC", r"S ?N ?C|SOCIETA IN NOME COLLETTIVO"), ("SAS", r"S ?A ?S|SOCIETA IN ACCOMANDITA SEMPLICE")]
PL_ = [("SPZOOSPK", r"SP(?:OLKA)? Z ?O(?:GRANICZONA|GR)? ?O(?:DPOWIEDZIALNOSCIA|DP)? (?:SPOLKA KOMANDYTOWA|SP(?:OLKA)? ?K(?:OM)?)"), ("SPZOO", r"SP(?:OLKA)? Z ?O(?:GRANICZONA|GR)? ?O(?:DPOWIEDZIALNOSCIA|DP)?"), ("SKA", r"SPOLKA KOMANDYTOWO AKCYJNA|S ?K ?A"), ("PSA", r"PROSTA SPOLKA AKCYJNA|P ?S ?A"), ("SA", r"SPOLKA AKCYJNA|S ?A"), ("SPK", r"SPOLKA KOMANDYTOWA|SP ?K"), ("SPJ", r"SPOLKA JAWNA|SP ?J"), ("SC", r"SPOLKA CYWILNA|S ?C")]
CZ_ = [("SRO", r"SPOLECNOST S RUCENIM OMEZENYM|SPOLOCNOST S RUCENIM OBMEDZENYM|(?:SPOL )?S ?R ?O"), ("AS", r"AKCIOVA SPOLECNOST|AKCIOVA SPOLOCNOST|A ?S"), ("VOS", r"V ?O ?S"), ("KS", r"K ?S")]
HU_ = [("KFT", r"KORLATOLT FELELOSSEGU TARSASAG|K ?F ?T"), ("NYRT", r"NYILVANOSAN MUKODO RESZVENYTARSASAG|NYRT"), ("ZRT", r"ZARTKORUEN MUKODO RESZVENYTARSASAG|ZRT|RESZVENYTARSASAG"), ("BT", r"BETETI TARSASAG|B ?T"), ("KKT", r"KKT")]
YU_ = [("JDOO", r"J ?D ?O ?O"), ("DOO", r"DRUSTVO S(?:A)? OGRANICENOM ODGOVORNOSCU|DRUZBA Z OMEJENO ODGOVORNOSTJO|D ?O ?O(?: ?E ?L)?"), ("DD", r"DIONICKO DRUSTVO|DELNISKA DRUZBA|D ?D"), ("AD", r"A ?D")]
BG_ = [("EOOD", r"E ?O ?O ?D"), ("OOD", r"O ?O ?D"), ("EAD", r"E ?A ?D"), ("AD", r"A ?D")]
RO_ = [("SRL", r"SOCIETATE(?:A)? CU RASPUNDERE LIMITATA|S ?R ?L(?: ?D)?"), ("SA", r"SOCIETATE(?:A)? PE ACTIUNI|S ?A")]
NL_ = [("BV", r"BESLOTEN VENNOOTSCHAP(?: MET BEPERKTE AANSPRAKELIJKHEID)?|B ?V"), ("NV", r"NAAMLOZE VENNOOTSCHAP|N ?V"), ("COOP", r"COOPERATI(?:E|EF|EVE)(?: U ?A)?|U ?A"), ("VOF", r"V ?O ?F"), ("CV", r"C ?V")]
BE_ = [("BV", r"BESLOTEN VENNOOTSCHAP(?: MET BEPERKTE AANSPRAKELIJKHEID)?|SOCIETE (?:PRIVEE )?A RESPONSABILITE LIMITEE|B ?V ?B ?A|S ?P ?R ?L ?U?|E ?B ?V ?B ?A|S ?R ?L|B ?V"), ("NV", r"NAAMLOZE VENNOOTSCHAP|SOCIETE ANONYME|N ?V|S ?A"), ("CV", r"C ?V ?B ?A|S ?C ?R ?L|C ?V|S ?C"), ("VZW", r"V ?Z ?W|A ?S ?B ?L")]
CH_ = [("GMBH", r"GESELLSCHAFT MIT BESCHRANKTER HAFTUNG|G ?M ?B ?H|S ?A ?R ?L|S ?A ?G ?L|L ?L ?C|LTD LIAB CO"), ("AG", r"AKTIENGESELLSCHAFT|SOCIETE ANONYME|A ?G|S ?A|LTD|INC")]
SE_ = [("AB", r"AKTIEBOLAG(?:ET)?(?: PUBL)?|A ?B(?: PUBL)?"), ("HB", r"HANDELSBOLAG(?:ET)?|H ?B"), ("KB", r"KOMMANDITBOLAG(?:ET)?|K ?B")]
DK_ = [("ASA", r"ALLMENNAKSJESELSKAP|A ?S ?A"), ("AS", r"AKTIESELSKAB|AKSJESELSKAP|A ?S"), ("APS", r"ANPARTSSELSKAB|AP ?S"), ("IVS", r"I ?V ?S"), ("KS", r"K ?S"), ("IS", r"I ?S")]
FI_ = [("OYJ", r"JULKINEN OSAKEYHTIO|O ?Y ?J(?: ABP)?|ABP"), ("OY", r"OSAKEYHTIO|O ?Y(?: A ?B)?|A ?B(?: OY)?"), ("KY", r"K ?Y"), ("OYJ", r"OYJ")]
PT_ = [("LDA", r"(?:SOCIEDADE )?UNIPESSOAL(?: LDA| LIMITADA)?|L ?D ?A|LIMITADA"), ("SA", r"SOCIEDADE ANONIMA|S ?A")]
BR_ = [("LTDA", r"(?:SOCIEDADE )?LIMITADA|LTDA(?: M ?E| EPP)?|EIRELI(?: M ?E| EPP)?"), ("SA", r"SOCIEDADE ANONIMA|S ?A")]
EN_ = [("PLC", r"PUBLIC LIMITED COMPANY|P ?L ?C"), ("DAC", r"DESIGNATED ACTIVITY COMPANY|D ?A ?C"), ("CLG", r"COMPANY LIMITED BY GUARANTEE|C ?L ?G"), ("LLP", r"LIMITED LIABILITY PARTNERSHIP|L ?L ?P"), ("LP", r"LIMITED PARTNERSHIP|L ?P"), ("PTYLTD", r"(?:PROPRIETARY|PTY|PTE|PVT|PRIVATE|P)(?: CO| COMPANY)? (?:LTD|LIMITED)"), ("LTD", r"(?:AND )?(?:CO(?:MPANY)?|CORP(?:ORATION)?)? ?(?:LTD|LIMITED)(?: CO(?:MPANY)?)?"), ("LLC", r"LIMITED LIABILITY COMPANY|L ?L ?C"), ("INC", r"INC(?:ORPORATED)?"), ("CORP", r"CORP(?:ORATION)?")]
TR_ = [("AS", r"ANONIM SIRKETI|A ?S"), ("LTD", r"(?:LTD|LIMITED)(?: STI| SIRKETI)?")]
BALT = [("UAB", r"UAB|UZDAROJI AKCINE BENDROVE"), ("SIA", r"SIA|SABIEDRIBA AR IEROBEZOTU ATBILDIBU"), ("OU", r"O ?U|OSAUHING"), ("AS", r"AKTSIASELTS|AKCIJU SABIEDRIBA|A ?S"), ("AB", r"AKCINE BENDROVE|A ?B"), ("MB", r"MAZOJI BENDRIJA|M ?B")]
OF = {**{c: ES_ for c in ("ES", "AD")}, **{c: LAT for c in "MX PE CL AR CO EC UY PY BO VE CR PA DO GT HN SV NI".split()}, **{c: FR_ for c in ("FR", "MC", "LU", "MA", "TN", "DZ", "SN", "CI")}, **{c: DE_ for c in ("DE", "AT", "LI")}, "IT": IT_, "SM": IT_, "PL": PL_, "CZ": CZ_, "SK": CZ_, "HU": HU_, **{c: YU_ for c in ("HR", "SI", "RS", "BA", "ME", "MK", "XK")}, "BG": BG_, "RO": RO_, "MD": RO_, "NL": NL_, "BE": BE_, "CH": CH_, "SE": SE_, "DK": DK_, "NO": DK_, "FO": DK_, "FI": FI_, "AX": FI_, "PT": PT_, "AO": PT_, "MZ": PT_, "BR": BR_, "TR": TR_, "LT": BALT, "LV": BALT, "EE": BALT}
COMPILED = {}
def _of(c):
    r = COMPILED.get(c)
    if r is None:
        F = [*OF.get(c, []), *([] if c in OF and c not in ("CH",) else EN_)]; body = "|".join(f"(?P<F{i}_{f}>{p})" for i, (f, p) in enumerate(F))
        r = COMPILED[c] = (re.compile(rf"(?:^|(?<= ))(?:{body})$"), re.compile(rf"(?<= )(?:{body})(?= )"), re.compile(rf"^(?:{body})(?= )"))
    return r
JOIN = {**{c: {"AND"} for c in "GB IE AU NZ CA SG HK IN ZA MT JE GG IM US".split()}, **{c: {"UND", "U"} for c in ("DE", "AT", "CH", "LI")}, **{c: {"ET"} for c in ("FR", "BE", "LU", "MC", "CH")}, **{c: {"Y", "E"} for c in "ES MX PE CL AR CO EC UY PY".split()}, **{c: {"E"} for c in ("IT", "PT", "BR")}, "NL": {"EN"}, "DK": {"OG"}, "NO": {"OG"}, "SE": {"OCH"}, "PL": {"I"}, "CZ": {"A"}, "SK": {"A"}, "RO": {"SI"}}   # "&" falls away, so the word for it does too
JOIN["BE"] = {"ET", "EN"}
SMALL = {"THE", "DE", "S", "A", "CO", "SOCIETE", "SOCIEDAD", "COMPANY"}; FRONT = {"RO": {"SC"}, "DE": {"FIRMA", "FA"}, "AT": {"FIRMA", "FA"}, "IT": {"DITTA"}, "FR": {"STE", "SOCIETE", "ETS", "ETABLISSEMENTS"}, "PL": {"FIRMA"}}
def legal(c, n):
    """(name without form, form or None), or (None, None) where nothing is left to match on."""
    w = [] if other_script(n) else words(n)   # the Latin letters inside a Japanese, Greek or Cyrillic name are not the name
    if not w: return None, None
    s = " ".join(w); end, mid, start = _of(c); f = None
    for _ in range(3):   # a form at the end, and one more before it ("... S.r.l. Unipersonale", "Spol. s r.o.")
        m = end.search(s)
        if not m or m.start() == 0: break
        g = m.lastgroup.split("_", 1)[1]; f = f or g; s = s[:m.start()].rstrip()
        if f and _ >= 1: break
    if c == "RO": s = re.sub(r"^S C (?=\w)", "", s)
    if not f:
        m = start.match(s)   # "SIA Lattelecom", "UAB Girteka", "SARL Dupont"
        if m and (len(m.group()) > 2 or c in ("EE", "LT", "LV", "FI", "SE")): f = m.lastgroup.split("_", 1)[1]; s = s[m.end():].strip()
    w = s.split(); fr = FRONT.get(c)
    while fr and len(w) > 1 and w[0] in fr: w = w[1:]
    j = JOIN.get(c, ()); k = [x for i, x in enumerate(w) if x not in SMALL and not (x in j and 0 < i < len(w) - 1)] or w
    return " ".join(k), f
CUT = re.compile(r"\s*(?:\bt/as?\b|\btrading as\b|\bd/?b/?a\b|\bformerly\b|\(formerly\b|\bNIP\b|\bCIF\b|\bul\.).*$", re.I); TAIL = re.compile(r"^(.*?)\s*\((?:[^()]|\([^()]*\))*\)[\s.,;]*$", re.S)   # a bracket at the very end
UNIT = re.compile(r"\b(AGENCE|DIREKTION|NIEDERLASSUNG|ZWEIGNIEDERLASSUNG|ZNL|NL|FILIALE|SUCURSAL|DELEGACION|BEREICH|ODDZIAL|SUCCURSALE|STANDORT|REGION|GESCHAFTSSTELLE|ETABLISSEMENT|DIVISION|BRANCH|SPARTE|HAUPTVERWALTUNG|DIRECTION|DEPARTMENT|CENTRE|WERK|BUREAU|OFFICE)\b")
def variants(c, n):
    """The name as written, then the same without what was added to it: a trading name, a bracket, a branch or an address after the legal form. Each with how sure a match on it is."""
    n = str(n or ""); out, had = [], set()
    def add(x, tag, sure):
        k = legal(c, x)
        if k[0] and len(k[0]) >= 4 and k not in had: had.add(k); out.append((*k, tag, sure))
    add(n, "name", .8); x = CUT.sub("", n)
    if x != n and len(x) > 4: add(x, "name before its trading name", .78)
    y = x; m = TAIL.match(x)   # "Invacare Corporation (Ohio corporation)": what follows the legal form is an explanation. "Old Navy (ITM) Inc." and "The Walt Disney Company (France) S.A.S." are companies of their own: a bracket inside a name is part of it
    if m and len(m[1]) > 4 and (legal(c, m[1])[1] or len(words(x[len(m[1]):])) >= 4): y = m[1]; add(y, "name without its bracket", .76)
    s = " ".join(words(y)); m = _of(c)[1].search(s)
    if m and m.start() > 4 and (UNIT.search(s[m.end():]) or re.search(r",.*\d|,\s*[^\W\d][\w.\- ]{2,24}$", y)): add(s[:m.end()], "name up to its legal form", .74)
    return out
def winners(n):   # an award to several firms at once names them all in one field, three dashes between them
    p = [x.strip(" ,;-") for x in re.split(r"\s*-{3,}\s*", str(n or ""))]; return [x for x in p if len(x) > 2] or [str(n or "")]
class Names:
    """The names of registered companies, looked up by name and form together. Where the form was not written, or the register does not write it, the name alone must belong to one company."""
    def __init__(self): self.d = {}
    def load(self, k, f, bid): o = self.d.setdefault(k, {}); o[f] = None if f in o and o[f] != bid else bid
    def add(self, c, n, bid):
        for k, f in stems(c, n): self.load(k, f, bid)
    def find(self, c, n):   # (bid, how, how sure), or None where the name is not there, or False where it is there and cannot be said to be one company
        no = None
        for k, f, tag, sure in wanted(c, n):
            o = self.d.get(k)
            if not o: continue
            if f and f in o: r = o[f]; sure += .05
            elif f and None in o and len(o) == 1: r = o[None]
            elif not f: v = set(o.values()); r = v.pop() if len(v) == 1 else None
            else: r = None   # only companies of another legal form carry this name
            if r: return r, tag, round(sure, 2)
            no = False
        return no
def stems(c, n):   # what a register's own name is filed under
    x = script_key(c, n)
    if x: return [(x, None)]
    k, f = legal(c, n); return [(f"{c}|{k}", f)] if c and k and len(k) >= 4 else []
def wanted(c, n):   # what a name in a notice, a trade record or a shareholder list is looked up under
    x = script_key(c, n); return [(x, None, "name", .8)] if x else [(f"{c}|{k}", f, t, u) for k, f, t, u in variants(c, n)] if c else []
