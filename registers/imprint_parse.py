"""What a company must state about itself in the legal notice of its own website (Germany: Digitale-Dienste-Gesetz section 5; Austria: E-Commerce-Gesetz section 5 and UGB section 14; Switzerland: UWG article 3): its name, register court and number,
VAT number and the people who may act for it. Only a page that carries a register number is read, so sole traders are left out. Kept: company, numbers, managing directors, board and chairman of the supervisory board. Not kept: address, telephone, e-mail,
editors responsible for the text, and everything else on the page."""
import html, re
COURT = {}   # every way a court is written -> as the German register writes it
for c in """Aachen;Amberg;Ansbach;Arnsberg;Aschaffenburg;Augsburg;Aurich;Bad Hersfeld;Bad Homburg v.d.H.=Bad Homburg;Bad Kreuznach;Bad Oeynhausen;Bamberg;Bayreuth;Berlin (Charlottenburg)=Berlin-Charlottenburg=Berlin Charlottenburg=Charlottenburg=Berlin;Bielefeld;Bochum;Bonn;Braunschweig;Bremen;Chemnitz;Coburg;Coesfeld;Cottbus;Darmstadt;Deggendorf;Dortmund;Dresden;Duisburg;Düren;Düsseldorf=Duesseldorf;Eschwege;Essen;Flensburg;Frankfurt/Oder=Frankfurt (Oder)=Frankfurt/ Oder=Frankfurt / Oder=Frankfurt Oder=Frankfurt(Oder)=Frankfurt (O)=Frankfurt an der Oder=Frankfurt a.d. Oder;Frankfurt am Main=Frankfurt a.M.=Frankfurt a. M.=Frankfurt/Main=Frankfurt/M.=Frankfurt;Freiburg=Freiburg im Breisgau=Freiburg i.Br.=Freiburg i. Br.;Friedberg;Fritzlar;Fulda;Fürth=Fuerth;Gelsenkirchen;Gießen=Giessen;Göttingen=Goettingen;Gütersloh=Guetersloh;Hagen;Hamburg;Hamm;Hanau;Hannover;Hildesheim;Hof;Ingolstadt;Iserlohn;Jena;Kaiserslautern;Kassel;Kempten (Allgäu)=Kempten;Kiel;Kleve;Koblenz;Köln=Koeln=Cologne;Königstein=Koenigstein;Korbach;Krefeld;Landau=Landau in der Pfalz=Landau i.d. Pfalz;Landshut;Leipzig;Lemgo;Limburg=Limburg an der Lahn=Limburg a.d. Lahn;Lübeck=Luebeck;Ludwigshafen a.Rhein (Ludwigshafen)=Ludwigshafen am Rhein=Ludwigshafen;Lüneburg=Lueneburg;Mainz;Mannheim;Marburg;Memmingen;Mönchengladbach=Moenchengladbach;Montabaur;München=Muenchen=Munich;Münster=Muenster;Neubrandenburg;Neuruppin;Neuss;Nürnberg=Nuernberg=Nuremberg;Offenbach am Main=Offenbach a.M.=Offenbach;Oldenburg (Oldenburg)=Oldenburg;Osnabrück=Osnabrueck;Paderborn;Passau;Pinneberg;Potsdam;Recklinghausen;Regensburg;Rostock;Saarbrücken=Saarbruecken;Schweinfurt;Schwerin;Siegburg;Siegen;Stadthagen;Steinfurt;Stendal;Stralsund;Straubing;Stuttgart;Tostedt;Traunstein;Ulm=Ulm/Donau;Walsrode;Weiden i. d. OPf.=Weiden i.d. OPf.=Weiden in der Oberpfalz=Weiden;Wetzlar;Wiesbaden;Wittlich;Wuppertal;Würzburg=Wuerzburg;Zweibrücken=Zweibruecken""".split(";"):
    a = c.split("="); COURT.update({x.lower(): a[0] for x in a})
CRX = re.compile(r"(?<![\wäöüß-])(" + "|".join(re.escape(x).replace(r"\ ", r"\s+") for x in sorted(COURT, key=len, reverse=True)) + r")(?![\wäöüß])", re.I)
NUM = re.compile(r"\b(HR\s?B|HR\s?A|GnR|Gen\.?R|PR)[\s.:,\-–]*(?:(?:Nr|Nummer|No|Register(?:nummer|nr))\b[\s.:]*)?((?:\d[\s.]?){1,7})(?!\d)(\s?(?:B|BB|HB|HRO|FF|NP|SB|KI|PI|FL|HL|P|CB|EE)\b)?", re.I)
VAT = re.compile(r"\bDE[\s.]?((?:\d[\s.]?){9})(?!\d)"); FN = re.compile(r"\bFN\s*(?:Nr\.?)?[\s:.]*(\d{2,3}[\s.]?\d{3}|\d{3,6})\s?([a-z])\b"); ATU = re.compile(r"\bATU\s?(\d{8})\b"); CHE = re.compile(r"\bCHE[\s-]?(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})\b")
FORM = r"(?:GmbH\s*&\s*Co\.?\s*(?:KGaA|KG|OHG)|(?:AG|SE|UG \(haftungsbeschränkt\)|UG|Stiftung|Limited|Ltd\.?|B\.V\.)\s*&\s*Co\.?\s*(?:KGaA|KG|OHG)|gGmbH|G\.?m\.?b\.?H\.?(?! ?&)|mbH|Gesellschaft mit beschränkter Haftung|UG\s*\(haftungsbeschränkt\)|UG|KGaA|Aktiengesellschaft|AG|SE|KG|OHG|Kommanditgesellschaft|e\.?\s?G\.?|eingetragene Genossenschaft|SA|Sàrl|Sagl)"
FIRM = re.compile(r"([A-ZÄÖÜ0-9][^\n|:;•©\"„“]{1,90}?[\s\-‑–&]\s?" + FORM + r")(?=$|[\s,.;|)\n])", re.M)
LABEL = re.compile(r"(?i)\b((?:einzel)?vertretungsberechtigte[rn]?\s+(?:geschäftsführer(?:in|innen)?|gesellschafter(?:in)?|vorstand)|vertretungsberechtigte[rn]?(?:\s+personen)?|gesetzlich(?:e[rn]?)?\s+vertret(?:er(?:in)?|en durch|ung)|vertreten\s+durch(?:\s+(?:den|die|ihre[n]?|seine[n]?))?(?:\s+(?:alleinige[nr]?|einzelvertretungsberechtigte[nr]?))?(?:\s+(?:geschäftsführer(?:in|innen)?|vorst(?:and|ände)(?:svorsitzende[nr]?)?|verwaltungsrat))?|geschäftsführende[rn]?\s+gesellschafter(?:in)?|geschäftsführer(?:in|innen|/in|\*in|:in)?|geschäftsführung|vorstand(?:svorsitzende[rn]?|smitglieder)?|vorstände|managing\s+directors?|board\s+of\s+(?:management|directors)|executive\s+board|chief\s+executive\s+officer|(?:vorsitzende[rn]?\s+(?:des\s+)?aufsichtsrat(?:e?s)?|aufsichtsratsvorsitzende[rn]?|chairman\s+of\s+the\s+supervisory\s+board))\b[\s:.\-–()]*")
TITLE = r"(?:(?:Prof|Dr|Dipl|Ing|Mag|DI|Univ|med|jur|rer|nat|phil|oec|pol|h\. ?c|habil|MBA|LL\.M|B\.Sc|M\.Sc|Kfm|Betriebsw|Wirt|Inform|FH|TU|dent|vet|Herr|Frau|Herrn|KommR|Ök|Kffr|Volksw|Wirtsch|Math|Phys|Chem|Arch|Bw|BA|BSc|MSc|Psych|Theol|Hr|Fr|Mr|Ms)[.\-]*\s*)"
PERSON = re.compile(r"^" + TITLE + r"*((?:[A-ZÄÖÜÉÇŞİŁŠŽČ][\w'’`´.\-äöüßéèêëàâáãåæøœçñóòôõíìîïúùûýžščřğıśłńćęąőű]*\s+)(?:(?:von|van|de|der|den|zu|zur|vom|di|da|del|dos|la|le|ten|ter|el|al|af|und zu|von der|van der|v\.)\s+)*(?:[A-ZÄÖÜÉÇŞİŁŠŽČ][\w'’`´.\-äöüßéèêëàâáãåæøœçñóòôõíìîïúùûýžščřğıśłńćęąőű]*(?:\s+(?=[A-ZÄÖÜÉÇŞİŁŠŽČ]))?){1,3})(?:\s*\(.{0,60}\))?$")
STOP = re.compile(r"(?i)\b(gmbh|mbh|ag|kg|ug|se|ohg|str|straße|strasse|weg|platz|allee|gasse|ring|damm|ufer|tel|telefon|fon|fax|mobil|e-?mail|mail|internet|web|www|http|amtsgericht|registergericht|handelsregister|register|hrb|hra|ust|umsatzsteuer|steuer|id|nr|nummer|sitz|gericht|deutschland|österreich|schweiz|germany|kontakt|impressum|datenschutz|haftung|inhalt|verantwortlich|redaktion|aufsicht|aufsichtsrat|aufsichtsbehörde|kammer|bank|iban|bic|konto|anschrift|adresse|postfach|geschäftsführer\w*|geschäftsführung|vorstand\w*|prokurist\w*|gesellschafter\w*|gesellschaft|verwaltung|vertretungs\w*|vertreten|vertreter\w*|angaben|firma|firmen\w*|unternehmen|copyright|design|konzept|gestaltung|webdesign|umsetzung|agentur|hosting|fotos?|bilder|bildnachweis|quelle|online|streit\w*|plattform|kommission|google|facebook|instagram|links?|home|startseite|menu|menü|service|team|karriere|jobs|news|shop|produkte|leistungen|datenschutz\w*|berufs\w*|gesetz\w*|zuständig\w*|land|stadt|gemeinde|kreis|the|and|our|your|uid|wien|berlin|hamburg|münchen|köln|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|uhr|öffnungszeiten|cookie\w*|alle|rechte|vorbehalten|stand|rechtlich\w*|hinweis\w*|\w*architekt\w*|\w*ingenieur\w*|\w*meister|\w*meisterin|inhaber\w*|\w*leitung|leiter\w*|baugewerblich\w*|staatlich\w*|geprüft\w*|diplom\w*|kauffrau|kaufmann|betriebswirt\w*|prokura|sprecher\w*|technisch\w*|allgemein\w*|mitglied\w*|gemäß|nach|wir|sie|ihr\w*|unser\w*|bitte|hier|mehr|zum|zur|für|mit|bei|auf|aus|stv|stellv\w*|ist|sind|hat|wird|durch|im|am|in|an|und|oder)\b")
def text(b):
    b = re.sub(r"(?is)<(script|style|noscript|svg|head|template)\b.*?</\1>", " ", b); b = re.sub(r"(?i)<(?:br|/?p|/?div|/?li|/?h\d|/?td|/?tr|/?dt|/?dd|/?section|/?address|/?table|/?ul|hr)\b[^>]*>", "\n", b); b = html.unescape(re.sub(r"<[^>]+>", " ", b)).replace("\xa0", " ").replace("\u200b", "").replace("\xad", "").replace("\u202f", " ")
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\r\f\v]+", " ", b))
def person(s):
    s = re.sub(r"^(?:Herrn?|Frau)\s+", "", s.strip(" .,:;-–•*|\t")); s = re.sub(r"\s*[,(].*$", "", s) if len(s) > 60 else s
    m = PERSON.match(s)
    if not m: return None
    n = re.sub(r"\s+", " ", m[1]).strip(" .-")
    if STOP.search(n) or len(n) < 5 or len(n) > 48 or re.search(r"\d|\.\w{2,}$", n) or len(n.split()) < 2 or all(len(w) < 3 for w in n.split()) or n.isupper() and len(n.split()) > 3: return None
    return n.title() if n.isupper() else n
def people(t, at):
    """The names that follow a label, up to the first thing that is not a name."""
    out = []; w = t[at:at + 420]; first = True
    for x in re.split(r"\n|,|;|/| und | & | u\. | sowie |•|\||·| and ", w):
        x = x.strip(" .:-–\t")
        if not x or re.fullmatch(r"(?i)" + TITLE + r"+", x) or re.fullmatch(r"(?i)\(?(?:ceo|cto|cfo|coo|cso|cmo|vorsitzender?|sprecher(?:in)?|m\.? ?sc\.?|b\.? ?sc\.?|mba|ll\.? ?m\.?|fh|dipl\.?.{0,24}|vors\.|stellv\. vorsitzender?|einzelvertretungsberechtigt)\)?", x): continue
        n = person(x)
        if not n: break
        i = w.find(x)
        if re.match(r"\s*(?:(?:&|und|\+|u\.)[^\n]{0,60}?)?\b(?:GmbH|KG|AG|OHG|UG|mbH|SE|GbR)\b", w[i + len(x):]): break   # the start of a firm's name, not a person
        if n not in out: out.append(n)
        if len(out) >= 12: break
    return out
def parse(page):
    t = text(page); R = {}
    if len(t) > 400_000: return None
    H = []
    for m in NUM.finditer(t):
        k = re.sub(r"\s", "", m[1]).upper(); k = {"GNR": "GnR", "GEN.R": "GnR", "GENR": "GnR"}.get(k, k); n = re.sub(r"\D", "", m[2]).lstrip("0")
        if not n or k == "PR" and not re.search(r"(?i)partnerschaftsregister", t): continue
        a, z = t[max(0, m.start() - 130):m.start()], t[m.end():m.end() + 90]; C = [(m.start() - (max(0, m.start() - 130) + x.end()), x[1]) for x in CRX.finditer(a)] + [(x.start() + 8, x[1]) for x in CRX.finditer(z)]
        G = [(d, c) for d, c in C if re.search(r"(?i)(?:amtsgericht|registergericht|\bAG|handelsregister|gericht|registriert|eingetragen|district court|local court)[^\n]{0,40}$", (a[:len(a) - d - len(c)] if d < 200 and a[max(0, len(a) - d - len(c)):len(a) - d] == c else a + " " + z[:max(0, d - 8)])[-60:])] or C
        c = COURT[re.sub(r"\s+", " ", min(G)[1]).lower()] if G else None
        if (k, n) not in [(h[0], h[1]) for h in H] or c: H = [h for h in H if (h[0], h[1]) != (k, n) or h[2]] ; H += [] if any((h[0], h[1]) == (k, n) for h in H) else [(k, n, c, m.start())]
    A = {(re.sub(r"\D", "", m[1]).lstrip("0"), m[2].lower()) for m in FN.finditer(t)}; Z = {"".join(m.groups()) for m in CHE.finditer(t)}
    if not H and not A and not Z: return None
    V = {re.sub(r"\D", "", m[1]) for m in VAT.finditer(t)}; U = {m[1] for m in ATU.finditer(t)}
    i = re.search(r"(?i)\b(?:impressum|imprint|legal notice|angaben gem|offenlegung)", t); s = i.start() if i else 0
    F = [re.sub(r"\s+", " ", m[1]).strip(" ,.-–") for m in FIRM.finditer(t[s:s + 6000])]; F = [re.sub(r"(?i)^(?:(?:20\d\d|die|der|das|firma|impressum|anbieter(?:in)?|betreiber(?:in)?|herausgeber(?:in)?|verantwortlich(?:er)?|angaben gemäß.{0,40}?|diensteanbieter|copyright|by|von|wir,?)\s+)+", "", f) for f in F if not re.search(r"(?i)^(?:HRB|HRA|GnR|abs\.|art\.|§)|\b(?:gesellschafterin|google|facebook|meta platforms|webdesign|hosting|agentur für)\b", f)]
    P, S = [], []
    for m in LABEL.finditer(t):
        sup = bool(re.search(r"(?i)aufsichtsrat|supervisory", m[1])); post = "Chairman of the supervisory board" if sup else "Managing shareholder" if re.search(r"(?i)gesellschafter", m[1]) else "Board member" if re.search(r"(?i)vorst|board|chief", m[1]) else "Managing director"
        for n in people(t, m.end()):
            if n not in [x[0] for x in P]: P.append((n, post))
    if not A and not Z and all(h[0] == "HRA" for h in H) and not any(re.search(r"\b(?:KG|OHG|KGaA|Kommanditgesellschaft)\b", f) for f in F) or re.search(r"\be\.\s?K(?:fm|fr|ffr)?\.|eingetragene[rn]? Kauf(?:mann|frau)", t[max(0, s - 200):s + 4000]) and not any(h[0] == "HRB" for h in H): return None   # a sole trader on the court's list: not read
    R = {"hr": [h[:3] for h in H], "fn": sorted(a + b for a, b in A), "che": sorted(Z), "vat": sorted(V), "atu": sorted(U), "firms": list(dict.fromkeys(F))[:6], "people": P[:14]}
    return R
