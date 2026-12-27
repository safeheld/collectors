"""Reads one decision of the French markets authority (AMF) on a shareholding threshold, as text from pdftotext -layout: who holds, which share of the capital and of the votes, since when, who stands behind the holder, and the members of a group acting together."""
import re
NUM = r"\d{1,3}(?:[ \u00a0\u202f]?\d{3})*(?:,\d+)?"; PCT = r"(\d{1,3}(?:[,.]\d+)?)\s?%"
MONTH = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
flat = lambda s: re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ").replace("\u202f", " ")).strip()
def num(s): s = str(s).replace(",", "."); v = float(s); return v if 0 <= v <= 100 else None
def day(s):
    m = re.search(r"(\d{1,2})(?:er)?\s+([a-zéûô]+)\s+(\d{4})", s or "", re.I); k = MONTH.get(m.group(2).lower()) if m else None
    return f"{m.group(3)}-{k:02d}-{int(m.group(1)):02d}" if k else None
FORM = r"(?:sociétés|société)\b(?:\s+(?:civile|commerciale|anonyme|en commandite(?: simple| par actions)?|en nom collectif|par actions(?: simplifiée?s?)?\b|simplifiée?s?\b|simple\b|coopérative(?: de crédit)?(?: à capital variable)?\b|à responsabilité limitée|simplifiée|unipersonnelle|européenne|de gestion(?: de portefeuille)?|de droit (?:(?:de l['’]|de la |des |du |de |d['’])?(?:[ÎI]les? (?:Ca[iï]mans?|Vierges(?: britanniques)?|de Man)|Royaume-Uni|[ée]tats?[- ][Uu]nis(?: d['’]Am[ée]rique)?|[ÉEeé]tat (?:du |de |de l['’])?[\w\-]+|[\w\-]+))(?:,?\s+(?:\()?(?:de l['’]|du |de la |des |d['’])(?:[ÉEeé]tat (?:de |du |de l['’])?)?[\w\-]+\)?)*|suisse|française|luxembourgeoise|américaine|britannique|allemande|belge|italienne|espagnole|néerlandaise|irlandaise|singapourienne|canadienne|japonaise|chinoise|norvégienne|suédoise|danoise|holding|familiale|patrimoniale|immobilière|d['’]investissement|private limited company|public limited company|par actions simplifiée à associé unique|à conseil d['’]administration|à directoire|\([^)]{2,25}\)))*"
LEAD = re.compile(rf"^(?:(?:et|de|que|par|notamment|enfin)\b|,|\s)*(?:(?:les|la|le)\b\s*|l['’]\s*)?(?:{FORM}(?!\s+Générale)|concert (?:formé|composé|constitué) (?:par|de|entre)|fonds (?:commun de placement|d['’]investissement)|fonds professionnel(?: de capital investissement)?|fonds|gérant|fondation (?=«)|établissement public(?: administratif)?)?\s*(?:dénommée\s*)?(?:«\s*)?", re.I)
MAN = re.compile(r"^(M\.|Mme|Mlle|Monsieur|Madame|Messieurs|MM\.|Mmes|M\s|le docteur|Dr)\s*", re.I)
FOOT = re.compile(r"^\s*(\d{1,2})\s*$|^\s*(\d{1,2})\s+(?=[A-ZÀ-Ý«])")
def split(t):   # the decision itself, and its numbered notes
    L = [l.rstrip() for l in t.replace("\f", "\n").split("\n")]; L = [l for l in L if not re.match(r"^\s*\d{3}C\d{3,5}(-\w+)*\s*$", l) and not re.match(r"^\s*FR\d{10}-\w+\s*$", l) and not re.match(r"^\s*\d{1,2}\s*/?\s*\d{0,2}\s*$" , l) or re.match(r"^\s*\d\s*$", l)]
    i = next((n for n, l in enumerate(L) if re.search(r"_{4,}", l)), len(L)); return L[:i], L[i + 1:]
def notes(L):
    out, k = {}, None
    for l in L:
        m = FOOT.match(l)
        if m: k = int(m.group(1) or m.group(2)); out[k] = l[m.end():]
        elif k and l.strip(): out[k] += " " + l.strip()
    return {k: flat(v) for k, v in out.items()}
def name(s):   # (name, person?, note number) from the words before "a déclaré"
    s = flat(s); s = re.sub(r"^.*?(?:courriers?|courriels?|déclarations?|lettres?)\b[^,]*?\d{4}(?:\s*(?:et|,)\s*(?:le\s+)?\d{1,2}(?:er)?\s+\w+\s+\d{4})*\s*(?:,\s*(?:complétés?|modifiés?|rectifiés?|régularisés?|dernièrement)[^,]*\d{4}\s*)*,\s*", "", s, flags=re.I) if re.search(r"\d{4}\s*,", s) else s
    s = re.sub(r"^(?:.*?(?:courriers?|courriels?)\s+(?:reçus?|du|en date du)\s+(?:le\s+)?\d{1,2}(?:er)?\s+\w+(?:\s+\d{4})?\s*,?\s*)+(?=(?:la|le|les|l['’]|M\.|MM\.|Mme|[A-Z]))", "", s)
    s = re.sub(r"^(?:Par|En|Au|À|A) [^,]{3,160}?,\s*(?=(?:la|le|l['’]|M\.|Mme|MM\.|les) ?)", "", s)
    s = re.sub(r"^.*\b(?:que|dont)\s+(?=(?:la|le|l['’]|M\.) ?)", "", s) if len(s) > 300 else s
    s = re.split(r"\s*,\s*(?:agissant|qui|en qualité|en sa qualité|dont|elle-même|elle-meme|lui-même|contrôlée|contrôlé|société de|gérée|représentée?|pour le compte|tant|en son nom|en tant)\b", s)[0]
    s = re.split(r"\s*,\s*(?:directement|indirectement|établissement public|société d|composé|crown corporation|de concert|des dirigeants)", s, flags=re.I)[0]
    k = None; m = re.match(r"^(.*?)\s*\((?!\w{1,14}\))", s)   # what is in brackets is the address; a short one is the holder's own short name
    if m and len(m.group(1)) > 2: s = m.group(1)
    s = re.sub(r"\s*\(\w{1,14}\)\s*$", "", s); s = s.strip(" ,;»“”\"")
    man = bool(MAN.match(LEAD.sub("", s)) or MAN.match(s)); many = bool(re.search(r"\bconcert\b|\bMM\.|\bMmes\b|^les\s|famille|groupe familial|consorts", s, re.I)); x = LEAD.sub("", s) if not MAN.match(s) else s; x = MAN.sub("", x)
    m = re.search(r"(?<=[A-Za-zÀ-ÿ.)])\s?(\d{1,2})$", x)
    if m and int(m.group(1)) < 12: k, x = int(m.group(1)), x[:m.start()]
    x = re.sub(r"^de Chine \(Taiwan\)\s*", "", x.strip(" ,;«»“”\"'’")); x = re.sub(r"^EPIC (?=Bpifrance)", "", x)
    return x, man, many, k
LAND = {"ETATS UNIS": "US", "ETATS UNIS D AMERIQUE": "US", "ROYAUME UNI": "GB", "GRANDE BRETAGNE": "GB", "ANGLETERRE": "GB", "ECOSSE": "GB", "LUXEMBOURG": "LU", "GRAND DUCHE DE LUXEMBOURG": "LU", "SUISSE": "CH", "BELGIQUE": "BE", "ALLEMAGNE": "DE", "PAYS BAS": "NL", "ITALIE": "IT", "ESPAGNE": "ES", "IRLANDE": "IE",
        "NORVEGE": "NO", "SUEDE": "SE", "DANEMARK": "DK", "FINLANDE": "FI", "AUTRICHE": "AT", "PORTUGAL": "PT", "SINGAPOUR": "SG", "REPUBLIQUE DE SINGAPOUR": "SG", "JAPON": "JP", "CHINE": "CN", "HONG KONG": "HK", "CANADA": "CA", "AUSTRALIE": "AU", "ILES CAIMANS": "KY", "ILES CAIMAN": "KY", "ILES VIERGES BRITANNIQUES": "VG",
        "JERSEY": "JE", "GUERNESEY": "GG", "ILE DE MAN": "IM", "MALTE": "MT", "MONACO": "MC", "PRINCIPAUTE DE MONACO": "MC", "QATAR": "QA", "EMIRATS ARABES UNIS": "AE", "ARABIE SAOUDITE": "SA", "KOWEIT": "KW", "ISRAEL": "IL", "INDE": "IN", "BRESIL": "BR", "MAROC": "MA", "TUNISIE": "TN", "COREE DU SUD": "KR", "TAIWAN": "TW", "GRECE": "GR",
        "POLOGNE": "PL", "REPUBLIQUE TCHEQUE": "CZ", "CHYPRE": "CY", "LIECHTENSTEIN": "LI", "ILE MAURICE": "MU", "MAURICE": "MU", "BERMUDES": "BM", "PANAMA": "PA", "LIBAN": "LB", "TURQUIE": "TR", "RUSSIE": "RU", "AFRIQUE DU SUD": "ZA", "MEXIQUE": "MX"}
def land(s):   # the holder's country, from the address in brackets: written out where it is not France
    import unicodedata
    for a in re.findall(r"\(([^()]{12,240})\)", s):
        k = " ".join(re.sub(r"[^A-Z ]", " ", unicodedata.normalize("NFKD", re.split(r"[,–]", a)[-1]).encode("ascii", "ignore").decode().upper()).split())
        if k in LAND: return LAND[k]
        for n in sorted(LAND, key=len, reverse=True):
            if k.endswith(" " + n): return LAND[n]
        if re.search(r"\b\d{5}\b\s+[A-ZÀ-Ý]|\b\d{5}\s*[A-ZÀ-Ý]", a) and not re.search(r"\b(?:FL|NY|CA|IL|MA|TX|NJ|CT|PA)\b", a): return "FR"
    return None
BADNAME = re.compile(r"\bet (?:la|les|de la) soci|déclar|franchi|Autorité des march|\bactions?\b|droits de vote|\bseuil|^\W*$|^(?:il|elle|ce|cette|ces|celle|celui|laquelle|lequel|déclarant)\b", re.I)
def good(n): return 2 < len(n) <= 110 and (n[0].isupper() or n[0].isdigit() or re.match(r"[a-z]?[A-Z]|[a-zé]+ (?:[A-Z]|d[eu]|des)", n)) and not BADNAME.search(n)
DECL = re.compile(r"(?P<who>(?:(?!\ba déclaré\b|\bont déclaré\b).){4,900}?)\s+(?:a|ont)\s+(?:également\s+)?déclaré\b(?P<what>.*?)(?=(?:\ba|\bont) déclaré\b|Par (?:le même|ce même) courrier, (?:la|les) déclaration|la déclaration d['’]intention suivante|_{4,}|$)", re.S)
def table(L):   # members of a group: name, shares, % of capital, votes, % of votes
    out = []
    for l in L:
        m = re.match(rf"^\s*(.+?)\s{{2,}}({NUM})\s+(\d{{1,3}}(?:,\d+)?|ns|-|<\s?0,01)\s?%?\s+({NUM})\s+(\d{{1,3}}(?:,\d+)?|ns|-|<\s?0,01)\s?%?\s*$", l)
        if not m or not re.search(r"[A-Za-z]{2}", m.group(1)): continue
        g = lambda x: num(x) if re.match(r"\d", x) else 0.0
        out.append((flat(re.sub(r"(?<=[A-Za-zé)])\s?\d{1,2}$", "", m.group(1))), g(m.group(3)), g(m.group(5))))
    return out
def behind(n):   # "Contrôlée par la société X", "détenue à 100% par M. Y"
    m = re.match(r"^(?:Société[^.]{0,120}?\s)?(?:elle-même\s+)?(?:contrôlée|détenue à 100\s?%|détenue intégralement|entièrement détenue|contrôlé)\s*(?:au plus haut niveau |exclusivement |majoritairement |en dernier lieu )?par\s+(.{3,160}?)(?:\.(?:\s|$)|,|;|\(| et (?:agissant|dont|a|qui)\b|$)", n or "", re.I)
    if not m: return None
    x = m.group(1); man = bool(MAN.match(x)); x = MAN.sub("", LEAD.sub("", x) if not man else x).strip(" ,;«»'’"); x = re.sub(r"\s*\d$", "", x); return (x, man) if len(x) > 2 and len(x) < 70 and x.count("(") == x.count(")") and not re.search(r"\b(?:laquelle|à hauteur|conjointement|formé|enfants)\b|^(?:famille|groupe familial|consortium|de groupe)\b|\bet\b.*\bet\b", x) and (x[0].isupper() or x[0].isdigit() or re.match(r"[a-z][A-Z]", x)) and not re.match(r"(?i)(?:elle|lui|eux|ses|son|sa|leurs?|un|une|des|plusieurs)\b", x) else None
def parse(t):
    A, B = split(t); N = notes(B); txt = flat(" ".join(A)); i = re.search(r"INFORMATIONS COMMUNIQU[ÉE]+S\.?|(?i:Déclaration de (?:franchissement|participation)[^.]{0,120}?commerce\))", txt); body = txt[i.end():] if i else txt; out = []; T = table(A)
    for m in DECL.finditer(body):
        w = m.group("what"); who = m.group("who"); who = who[max(who.rfind("(Euronext"), 0):] if "(Euronext" in who else who; who = re.sub(r"^\(Euronext[^)]*\)\s*(?:\d\.)?\s*", "", who); who = re.split(r"(?<=[a-zéè]{4})\d?\.\s+(?:\d\.\s+)?(?=[A-ZÀ])", who)[-1]
        if not re.search(r"franchi|détenir|détention", w): continue
        nm, man, many, k = name(who); s = w.split("Ce franchissement")[0].split("Ces franchissements")[0]
        p = re.search(rf"soit\s*(?:,?\s*(?:au total|respectivement|globalement|à cette date)\s*,?\s*)?{PCT}\s*du capital(?:\s+et\s+(?:de\s+)?{PCT}\s*des droits de vote|\s+et\s+(?:autant\s+)?des droits de vote)", s); cap = votes = None
        if p: cap = num(p.group(1)); votes = num(p.group(2)) if p.group(2) else cap
        else:
            c, v = re.search(rf"soit\s*{PCT}\s*du capital", s), re.search(rf"(?:soit|représentant)\s*{PCT}\s*des droits de vote", s); cap, votes = num(c.group(1)) if c else None, num(v.group(1)) if v else None
            if cap is None and votes is None and re.search(r"ne (?:plus )?détenir\s*(?:,[^,]*,)?\s*(?:plus\s*)?(?:aucune?|d['’]action)|ne plus détenir|ne détient plus aucune", w): cap = votes = 0.0
        if cap is None and votes is None: continue
        d = re.search(r"\ble\s+(\d{1,2}(?:er)?\s+\w+\s+\d{4})", w); out.append({"holder": nm, "land": land(who), "person": man, "group": many, "capital": cap, "votes": votes, "day": day(d.group(1)) if d else None, "way": "down" if "en baisse" in s else "up" if "en hausse" in s else None, "behind": behind(N.get(k)) if k else None})
    out = [x for x in out if x["group"] or good(x["holder"])]
    return out, [x for x in T if good(x[0]) and not re.search(r"(?i)^(?:sous-?)?total|^ensemble|concert|^autres?\\b|^public|^flottant|auto-?(?:détention|contrôle)", x[0])]
