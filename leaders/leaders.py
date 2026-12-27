"""leaders: who runs a firm, by the firm's own website. Given a name, a country and the site, it reads robots.txt first and obeys it, then the home page and at most 6 pages of the same site (team, management, board, about, legal notice, contact, privacy), one a second,
and returns the people the site itself says run or own the firm: name, role, page, the exact words. Only directors, managing directors, chief executives, presidents, chairmen, founders, owners, board members, trustees, general managers, and partners of a partnership.
A name counts as proven only where the site shows it belongs to this very firm: its full legal name, its number, or its name together with its town, and no other company named as the site's owner. Everything else is returned as "not proven".
Left out: staff, testimonials, authors, clients, advisory boards, former people, founders of long ago, titles used as a rank, and anything next to another organisation's name. No address, telephone, e-mail, birth date or picture is read out.
Use: from leaders import leaders; leaders("Acme Ltd", "GB", "acme.co.uk", number="01234567", town="Leeds")      Command line: leaders.py "Acme Ltd" GB acme.co.uk [number] [town]"""
import collections, html, json, os, re, subprocess, sys, time, unicodedata, urllib.parse as up, urllib.robotparser as rp
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; BOT = "Buckingham-Intelligence"; MAXPAGES = 6; SIZE = 2_500_000
U = "A-ZÀ-ÖØ-ÞĀĂĄĆĈĊČĎĐĒĔĖĘĚĜĞĠĢĤĦĨĪĬĮİĴĶĹĻĽĿŁŃŅŇŌŎŐŒŔŖŘŚŜŞŠŢŤŦŨŪŬŮŰŲŴŶŸŹŻŽȘȚΑ-ΩΆΈΉΊΌΎΏЀ-Я"; L = "a-zà-öø-ÿāăąćĉċčďđēĕėęěĝğġģĥħĩīĭįıĵķĺļľŀłńņňōŏőœŕŗřśŝşšţťŧũūŭůűųŵŷźżžșțα-ωάέήίόύώϊϋΐΰςа-яѐ-џґ"
def fold(s): return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c)).replace("ł", "l").replace("ø", "o").replace("đ", "d").replace("ß", "ss").replace("æ", "ae")
ONE = {"limited": "ltd", "incorporated": "inc", "corporation": "corp", "company": "co", "private": "pvt", "aktiengesellschaft": "ag", "proprietary": "pty"}
def same(s): return " ".join(ONE.get(w, w) for w in s.split())
def flat(s): return re.sub(r"[^a-z0-9\u0370-\u03ff\u0400-\u04ff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+", " ", fold(s).replace("&", " and ")).strip()
# ---------- the page as pieces of text, in order, each with its heading level and whether it stands in a block that is about somebody else
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}; DROP = {"script", "style", "noscript", "svg", "template", "select", "iframe", "canvas", "object", "head"}
INLINE = {"a", "b", "strong", "i", "em", "span", "small", "u", "font", "sup", "sub", "abbr", "mark", "label", "time", "bdi", "cite"}
TAG = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<(/?)([a-zA-Z][\w:-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.S)
BADC = re.compile(r"(?i)(?:^|[\s_-])(?:testimonials?|quotes?|reviews?|clients?|customers?|case-?stud(?:y|ies)|portfolio|blogs?|news|press|events?|webinars?|speakers?|authors?|comments?|related|alumni|advisors?|advisory|awards?|podcasts?|insights?)(?:$|[\s_-])")
def pieces(page):
    out, stack, drop, last = [], [], None, 0
    def add(t, brk):
        t = re.sub(r"\s+", " ", html.unescape(t).replace("\xa0", " ").replace("\u200b", "").replace("\xad", "")).strip()
        if t: h = next((int(x[0][1]) for x in reversed(stack) if re.fullmatch(r"h[1-6]", x[0])), 0); out.append({"t": t, "h": h, "bad": any(x[1] for x in stack), "in": bool(stack and stack[-1][0] in INLINE), "b": block[0], "nav": any(x[0] == "nav" for x in stack), "foot": any(x[0] == "footer" for x in stack)})
    block = [0]
    for m in TAG.finditer(page):
        if drop is None: add(page[last:m.start()], False)
        last = m.end(); n = (m[2] or "").lower()
        if not n: continue
        if drop: 
            if m[1] and n == drop: drop = None
            continue
        if m[1]:
            if any(x[0] == n for x in stack):
                while stack:
                    if stack.pop()[0] == n: break
        elif n in DROP:
            if not m[3].rstrip().endswith("/") and re.compile("</" + n, re.I).search(page, last): drop = n      # a block that is never closed hides nothing
        elif n not in VOID and not m[3].rstrip().endswith("/"):
            a = re.search(r"(?i)\bclass\s*=\s*(\"[^\"]*\"|'[^']*')", m[3]); i = re.search(r"(?i)\bid\s*=\s*(\"[^\"]*\"|'[^']*')", m[3]); k = " ".join(x[1].strip("\"'") for x in (a, i) if x)
            stack.append((n, n == "blockquote" or n not in ("html", "body", "main") and bool(BADC.search(k)) and not re.search(r"(?i)team|leader|board|management|people|director", k)))
        if n not in INLINE: block[0] += 1
    if drop is None: add(page[last:], False)
    return out
# ---------- names
FIRST = set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "firstnames.txt"), encoding="utf-8").read().split())   # real first names seen at least twice in official registers
COMMON = set(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "commonwords.txt"), encoding="utf-8").read().split())   # ordinary words of company sites (tools/common.py)
def known(n): w = [x.strip(".'") for x in fold(n).split()]; return next((x for x in w[:-1] if len(x) > 1), w[0]).split("-")[0] in FIRST      # the first name that is not an initial
PART = r"(?:van der|van den|van de|von der|von und zu|de la|de los|de las|dela|van|von|de|der|den|di|da|del|della|dei|dos|das|do|du|la|le|ter|ten|el|al|bin|bint|ben|af|av|zu|zur|vom|y|e|st\.?|mc|o')"
W1 = f"[{U}][{L}{U}'’´`-]*[{L}][{L}{U}'’´`-]*"; INI = f"[{U}]\\.?(?:[- ]?[{U}]\\.)*"; TOK = f"(?:{W1}|{INI}(?=[\\s.]|$))"
NAME = re.compile(rf"^{TOK}(?:\s+(?:{PART}\s+){{0,2}}{TOK}){{1,4}}$"); CAPS = re.compile(rf"^[{U}'’´`.-]{{1,}}(?:\s+[{U}'’´`.-]+){{1,4}}$")
PRE = re.compile(r"^(?:(?:mr|mrs|ms|miss|dr|prof|professor|sir|dame|lord|hon|the hon|rev|eng|ing|dipl\.?-?ing|dipl\.?-?kfm|mag|dott|dott\.ssa|dr\.ssa|avv|arch|sr|sra|d|dña|don|doña|m|mme|herrn|herr|frau|attorney|atty|architekt|architektin|rechtsanwalt|rechtsanwältin|notar|notarin|steuerberater|steuerberaterin|h\.c|mba|lic|cpa|adv|ca|cs|shri|smt|dhr|mevr|drs|mr\.dr)(?:\.\s*|\s+))+", re.I)
POSTN = re.compile(r"(?:\s*[,(]\s*|\s+)(?:(?:ph\.?\s?d|m\.?b\.?a|c\.?p\.?a|c\.?f\.?a|esq|jr|sr|ii|iii|iv|p\.?e|m\.?d|j\.?d|ll\.?[bm]|b\.?sc|m\.?sc|b\.?a|m\.?a|bcom|fca|aca|acca|cima|riba|mriai|friai|obe|mbe|cbe|kbe|qc|kc|sc|am|ao|oam|faicd|gaicd|cissp|pmp|aia|leed ap|ncarb|rics|mrics|frics|cfp|cima|hons|frcs|ca|cs|icma|din|he/him|she/her|they/them)\.?\)?(?=$|[\s,)]))+\s*$", re.I)
NOTNAME = set("""equal housing lender opportunity member employer community first federal national savings routing holiday holidays online mobile lobby drive reserved rights loans checking about above accessibility account accounts acquisition act addition address administration advisory advisor advisors after agency agent agreement alliance all also alternative america american amsterdam analyst and announcement annual apply architects architecture area article asia asset assistant associate associates association at audit australia authority award awards back bank banking based become behind berlin best beyond board bond book bookkeeping branch brand brussels budget building
business businesses but buy by call canada capital care career careers case center central centre ceo certified chair chairman chairperson chairwoman change charity chief china choose city claims click client clients close club co collection college commerce commercial commission committee committees communications community companies company complaints compliance conditions conduct connect construction consultancy consultant consulting contact content contracts control cookie cookies copyright corp corporate corporation
council country county court credit customer customers daily data date dear deputy department design development digital director directors discover district division do documents download dr dubai duties east education email employee employees energy engineer engineering english enquiries environment equipment equity estate europe european event events every executive executives experience expert experts explore export family faq features february finance financial find firm first focus follow food for foundation
founded founder founders free freight friday from full fund funds future general get global go good goods governance government great group guide have he head health hear heating help her here his history holding holdings home homes hong hotel hours house how human if immigration impact important in inc independent india individual industrial industries industry info information infrastructure innovation inquiries insights institute insurance integrated international investment investments investor investors is it its january
join journey july june key kingdom knowledge kong land language latest law lead leader leaders leadership learn learning leasing legal let life limited linkedin list live llc llp loan loans local logistics london long ltd made mail main make management manager managers managing manufacturing map march market marketing markets materials may media meet meeting member members membership message mission mobile monday month more mortgage my national near network new news next no north not november now number october of office officer
officers offices official on one online open operating operations opportunities options or order organisation organization other our out over overview owner owners page paris partner partners partnership payment payments people personal phone planning platform please policies policy portfolio position post postal power practice president press privacy private procurement product production products professional professionals profile program project projects property protection provider public purchase quality quarterly questions quick read real
recent recruitment region regional register registered registration regulatory relations rent report reports request research residential resource resources responsibility responsible results retail reviews right rights risk road safety sale sales san saturday savings school science search secretary section sector secure security see sell senior september service services share shareholder shareholders she shipping shop sign singapore site sitemap small social software solution solutions south special specialist staff standards start state
statement states status store stories story strategic strategy street strength success suite sunday supervisory supplier support sustainability sustainable system systems talent talk tax team teams technical technologies technology telephone tenders terms testimonials thank the their they this thursday time to today together tools top trade trading training transport treasurer treasury trust trustee trustees tuesday twitter uk under union unit united university unternehmen us use user values vice video view vision visit was washington watch we web website
wednesday welcome west what when where which who why with within women work working world worldwide yard year years york you your zurich facebook instagram youtube board-certified cert cto cfo coo cio vp svp evp avp hr it pr geschäftsführer geschäftsführung vorstand aufsichtsrat vorsitzender impressum datenschutz kontakt handelsregister amtsgericht telefon straße strasse platz gérant directeur président présidente mentions légales direction équipe conseil société siège capital adresse presidente director consejero consejo administrador
empresa sociedad aviso equipo gerente amministratore delegato consiglio società sede legale azienda chi siamo prezes zarząd zarządu spółka oy ab as aps bv nv gmbh ag se plc pty kft zrt sp ooo ооо ао генеральный директор компания управител директор совет physicist physician medical liaison curriculum coordinator technician therapist scientist researcher developer designer supervisor administrator receptionist bookkeeper accountant apprentice volunteer intern instructor estimator superintendent representative spokesperson co-founder cofounder consultants engineers staffing payroll wellness nutrition angaben fisioterapia büro filiale niederlassung zentrale honoring remembering congressman senator beng ceng meng mistructe ingenieurkammer architektenkammer handwerkskammer steuerberaterkammer finanzamt aufsichtsbehörde bezirksregierung landesamt württemberg adjunct professor lecturer americans chinese dział oddział działu biuro abteilung bereich ufficio dipartimento département afdeling departamento employees veterans families friends brothers sisters volunteers retired regulator regulators ombudsman geschäftsführender gesellschafter gesellschafterin bauwesen beratender ingenieur stadtplaner bauingenieur bauleitung gruppe groupe gruppo grupo""".split())
def name(s):
    """A person's full name, or None."""
    s = s.strip(" \t,;:.|–—-•*·\"“”"); s = PRE.sub("", s); p = None
    while p != s: p = s; s = POSTN.sub("", s).strip(" ,;.")
    if not 5 <= len(s) <= 45 or re.search(r"[\d@/&!?%()<>|_+=:;]|\.\w{2,}$", s): return None
    if CAPS.match(s) and not re.search(f"[{L}]", s) and sum(len(w.strip(".")) > 1 for w in s.split()) >= 2: s = " ".join(w if len(w) < 3 and "." in w else w[0] + w[1:].lower() if "'" not in w and "’" not in w and "-" not in w else re.sub(f"(^|['’-])([{U}])([{U}]*)", lambda m: m[1] + m[2] + m[3].lower(), w) for w in s.split())
    if not NAME.match(s): return None
    w = [x.strip(".'’").lower() for x in s.split()]; big = [x for x in w if len(x) > 1 and not re.fullmatch(PART, x)]
    if len(big) < 2 and not (len(big) == 1 and re.match(f"^{INI}\\s", s) and len(big[0]) > 3): return None
    return None if any(x in NOTNAME or len(x) > 18 and "-" not in x for x in w) or len(set(w)) < len(w) - 1 or not known(s) and any(fold(x) in COMMON for x in w) else re.sub(r"\s+", " ", s)
# ---------- roles that run or own a firm, in the languages of the open cases; the first that fits is the role
ROLES = [("Chief executive", r"chief executive(?: officer)?|\bc\.?e\.?o\.?\b|chief exec\b|amministratore delegato|consejero delegado|administrador[- ]delegad[oa]|directeur g[ée]n[ée]ral|directrice g[ée]n[ée]rale|director general|diretor[- ]geral|direttore generale|vorstandsvorsitzende[rn]?|sprecher(?:in)? (?:des vorstands|der gesch[äa]ftsf[üu]hrung)|toimitusjohtaja|verkst[äa]llande direkt[öo]r|\bvd\b|administrerende direkt[øo]r|adm\. dir\.?|daglig leder|algemeen directeur|prezes(?: zarz[ąa]du)?|gener[áa]ln[íi] [řr]editel(?:ka)?|vez[ée]rigazgat[óo]|генеральный директор|изпълнителен директор|главен изпълнителен директор|διευθ[υύ]νων σ[υύ]μβουλος|genel m[üu]d[üu]r|generalinis direktorius|generálny riaditeľ|director executiv"),
 ("Managing director", r"managing director|gesch[äa]ftsf[üu]hrer(?:in|innen)?|gesch[äa]ftsf[üu]hrung|gesch[äa]ftsleiter(?:in)?|g[ée]rante?s?\b|amministratore unico|amministratrice unica|administrador(?:a)? [úu]nic[oa]|s[óo]cio[- ]gerente|zaakvoerder|jednatel(?:ka|é)?|ügyvezet[őo](?: igazgat[óo])?|konatel|управител|управляющий директор|direttore responsabile unico|direktorius|direkt[øo]r|legal representative|rechtsgeldig vertegenwoordiger|legale rappresentante|representante legal|repr[ée]sentant l[ée]gal"),
 ("Chairman", r"chair(?:man|woman|person)?(?: of the (?:supervisory )?board(?: of directors)?)?|vorsitzende[rn]? des (?:aufsichtsrats|vorstands)|pr[ée]sidente? du conseil(?: d.administration)?|presidente del (?:consiglio di amministrazione|consejo(?: de administraci[óo]n)?|cda)|voorzitter|styreleder|styrelseordf[öo]rande|председател(?:ь)?(?: на съвета на директорите| совета директоров)?|hallituksen puheenjohtaja|πρ[όο]εδρος|y[öo]netim kurulu ba[şs]kan[ıi]"),
 ("President", r"president|pr[ée]sidente?|presidente"),
 ("Owner", r"(?:co-?|business |sole |the )?owner|owner-operator|proprietor|inhaber(?:in)?|propri[ée]taire|propietari[oa]|titolare|eigenaar|w[łl]a[śs]ciciel(?:ka)?|majitel(?:ka)?|tulajdonos|собственик|владелец"),
 ("Founder", r"(?:co-?)?founder|founding (?:director|partner|member|principal)|gr[üu]nder(?:in)?|fondat(?:eur|rice)|fundador(?:a)?|fondat(?:ore|rice)|oprichter|za[łl]o[żz]yciel(?:ka)?|zakladatel(?:ka)?|alap[íi]t[óo]|основател(?:ь)?|perustaja|grundare|gr[üu]nder|kurucu"),
 ("General manager", r"general manager|gerente general|gerente|country manager"),
 ("Trustee", r"trustee"),
 ("Board member", r"(?:non-?executive|executive|independent|company|board|statutory|lead independent|shareholder|nominee|alternate|whole-?time|joint) director|(?:board|vorstands|aufsichtsrats|bestuurs|styre|styrelse)[- ]?(?:member|mitglied|lid|medlem|ledamot)|member of the (?:board|management board|executive board|supervisory board)(?: of directors)?|vorstand|cz[łl]onek zarz[ąa]du|consiglier[ea]|consejer[oa]|administrat(?:eur|rice)|membre du (?:conseil|directoire)|membro del consiglio|член на съвета|член совета|hallituksen j[äa]sen|μ[έε]λος δ\.?σ|bestuurder|[čc]len p[řr]edstavenstva|igazgat[óo]s[áa]gi tag"),
 ("Director", r"director|directeur|directrice|direttore|diretor"),
 ("Partner", r"(?:managing |senior |equity |name |founding )?partner|gesellschafter(?:in)?|associ[ée]e?|soci[oa]|partenaire|vennoot|maat|sz[óo]?wsp[óo]lnik|wsp[óo]lnik")]
POSTS = re.compile(r"(?i)\b(?:officer|manager|director|president|chair(?:man|woman|person)?|head of|counsel|secretary|treasurer|partner|founder|owner|principal|trustee|ceo|cfo|coo|cto|cio|cmo|vp|lead|executive|supervisor|coordinator|specialist|analyst|engineer|consultant|associate|advisor|member of|geschäftsführer(?:in)?|vorstand|gérant|directeur|directrice|director[a]?|gerente|presidente|prezes|członek|amministratore|consigliere|bestuurder|partenaire|inhaber(?:in)?|prokurist(?:in)?|leiter(?:in)?)\b"); ROLES = [(n, re.compile(r"(?i)(?<![\w-])(?:" + p + r")(?![\w])")) for n, p in ROLES]; ANY = re.compile("|".join("(?:" + r.pattern.replace("(?i)", "") + ")" for _, r in ROLES), re.I)
# said beside a role, these make it somebody else's post, a rank below the top, or a post of the past
NOT = re.compile(r"(?i)\b(?:(?:19|20)\d\d\s?[-–—]\s?(?:19|20)\d\d|(?:bis|until|to|jusqu.en) (?:19|20)\d\d|former(?:ly)?|ex-|past|retired|emeritus|emerita|honorary|late|previous(?:ly)?|until|ehemalig\w*|ancien(?:ne)?|assistant|assistenz|assistentin|secretary to|office of|prokurist\w*|ppa|deputy|stellvertretend\w*|stellv\.?|vice|vize\w*|sub-?|adjoint\w*|adjunct|associate|advisory|advisor|adviser|consultant|beirat\w*|account|sales|marketing|creative|art|technical|technology|it|hr|human|rh|drh|daf|dsi|people|talent|finance|financial|commercial|operations?|operating|project|program(?:me)?|product|process|design|research|clinical|medical|nursing|education|training|regional|area|branch|market|district|division(?:al)?|departments?|department|country|site|store|shop|plant|factory|hotel|property|properties|community|communications?|development|business development|engineering|logistics|supply|procurement|quality|safety|legal(?! rep)|compliance|risk|audit|investment|portfolio|wealth|private|relationship|client|customer|salon|spa|restaurant|kitchen|digital|data|media|content|brand|events?|music|film|photo\w*|casting|funeral|athletic|sports?|studio|data protection|datenschutz\w*|publication|r[ée]daction|publicaci[óo]n|editor\w*|redakt\w*|spiritual|programs|senior director|director of|head of|directeur de|directrice de|director de|direttore d|directeur des|responsable|global|emea|apac|europe|americas|asia|group (?:sales|finance|hr|marketing)|city|state|chapter|student|class|club|school|faculty|practice|team|unit|desk|service|services|support|partnerships?|alliances?|channel|public|government|investor|affairs|relations|sustainability|innovation|strategy|strategic|transformation|insurance|lending|loan|credit|mortgage|trust officer|treasury|tax|accounting|controller)\b")
KEEP = re.compile(r"(?i)\b(?:chief (?:operating|financial|technology|information|marketing|commercial|risk|legal|compliance|product|investment|strategy|people) officer|c[fotis]o|secretary|treasurer|corporate secretary|company secretary|board of directors|supervisory board|management board|audit committee|risk committee|remuneration committee|nomination committee|committee)\b")   # may stand beside a top post without changing it
FORMS = r"(?:inc|incorporated|llc|l l c|ltd|limited|co|company|corp|corporation|plc|gmbh|mbh|ag|se|sa|s a|spa|s p a|srl|s r l|sca|bv|b v|nv|n v|pvt|private|pte|pty|kk|k k|kabushiki kaisha|sp z o o|z o o|sarl|s a r l|kft|zrt|nyrt|oy|oyj|ab|publ|as|a s|asa|aps|lp|l p|llp|l l p|sas|sl|s l|slp|s l p|jsc|ojsc|pjsc|cjsc|uab|ad|ead|ood|eood|kg|ohg|ug|haftungsbeschrankt|eg|e g|ev|bhd|sdn|tbk|pt|na|n a|national association|doo|d o o|dd|sro|s r o|coop|soc coop|cooperativa|scrl|dac|designated activity company|unlimited|kaisha|cv|c v|vof|nl|ооо|ао|оао|зао|ад|оод|еоод|ltda|lda|eireli|sab de cv|s a b de c v|sa de cv|s a de c v|de cv)"
HAN = r"股份有限公司|有限责任公司|有限責任公司|有限公司|株式会社|合同会社|有限会社|주식회사|㈜|\(주\)|（주）|（株）|\(株\)"
def core(n):   # the name without its legal form
    n = re.sub(r"_\d+$", "", n); k = flat(re.sub(HAN, " ", re.sub(r"(?i)\((?:haftungsbeschränkt|formerly[^)]*|vormals[^)]*|ex [^)]*)\)", " ", n))) or flat(n); p = None
    k = re.sub(r"^the ", "", k)
    while p != k: p = k; k = re.sub(r"(?:^| )" + FORMS + r"$", "", k).strip()
    return k or flat(n)
PLACES = set("uk gb europe european eu ireland malta hongkong hong kong germany deutschland china shanghai india australia canada usa us america americas asia pacific apac emea international singapore japan france italia italy spain espana iberia nederland netherlands benelux belgium luxembourg switzerland schweiz suisse austria osterreich poland polska nordic sweden norway denmark finland africa brasil brazil mexico turkey middle east gulf dubai london".split())
def initials(n): w = core(n).split(); return {"".join(x[0] for x in w), "".join(x[0] for x in w if x not in ("of", "the", "and", "for")), "".join(x[0] for x in w if x not in PLACES), "".join(x[0] for x in w if x not in PLACES | {"of", "the", "and"})} - {"", *"abcdefghijklmnopqrstuvwxyz"}
PARTNERSHIP = re.compile(r"(?i)\b(?:l\.?l\.?p|partners|partnership|partnerschaft|partg|s\.?l\.?p|maatschap|v\.?o\.?f|gbr|g\.?b\.?r|& co|associates|architects|solicitors|advocaten|notare|notaires|avocats|abogados|k\.?g|o\.?h\.?g|spółka jawna)\b")
def role1(t, firm):
    """(house role, why not). The words may name nothing but the post, the firm itself, or a seat on its board."""
    s = t.strip(" ,;:–—-|•·"); 
    if len(s) > 110: return None, "too long to be a post"
    seat = re.search(r"(?i)\bchair\w*\b[^,;|/]{0,45}\bcommittees?\b|\bcommittee chair\w*", s)      # heads a committee: a seat on the board, not its chair
    if seat: s = (s[:seat.start()] + " " + s[seat.end():]).strip(" ,;/|&-") or "board member"
    m = ANY.search(s)
    if not m: return ("Board member", None) if seat else (None, "no post that runs the firm")
    x = KEEP.sub(" ", s); own = set(flat(re.sub(r"_\d+$", "", firm)).split()); said = set(flat(s).split()); apart = own & PLACES; brand = {w for w in core(firm).split() if w not in PLACES and len(w) > 2 and w not in ("bank", "the", "and", "group", "capital", "holding", "holdings")}
    if apart and said & brand and not said & apart and not said & initials(firm): return None, "a post at the parent, not at this firm"
    if re.search(r"(?i)\b(?:emea|apac|japac|latam|dach|nordics?|benelux|iberia|mena|uki|cee|asia[- ]pacific|north america|americas|middle east)\b", s) and not own & {"emea", "apac", "latam", "americas", "pacific", "america", "east", "dach", "nordic", "nordics", "benelux", "iberia", "cee"}: return None, "a post for a region of the world"
    if re.search(r"(?i)\bgroup\b", s) and not re.search(r"(?i)\b(?:group|holdings?|gruppe|groupe|gruppo|grupo|plc|ag|se)\b", firm): return None, "a post at the parent, not at this firm"
    if re.search(r"(?i)\b(?:holdings?|bancorp\w*|bancshares|parent)\b", s) and not re.search(r"(?i)\b(?:holdings?|bancorp\w*|bancshares)\b", firm) or re.search(r"(?i)\binterim\b", s) and re.search(r"(?i)\binterim\b", firm): return None, "a post at the parent, not at this firm"
    if said & PLACES - own - {"international"}: return None, "a post for one country or town"
    x = re.sub(r"(?i)(?<!\w)" + re.escape(re.sub(r"_\d+$", "", firm).strip()).replace(r"\ ", r"\s+") + r"(?!\w)", " ", x)      # the firm's whole name first; then its words, but not a word that also names a department ("Design Director" at 34F Design)
    for tok in sorted((w for w in own | {i for i in initials(firm) if len(i) > 1} if not NOT.fullmatch(w)), key=len, reverse=True):
        if len(tok) > 2 or tok in initials(firm) or tok in PLACES: x = re.sub(r"(?i)\b" + re.escape(tok) + r"\b", " ", x)
    if NOT.search(x):
        return None, "a post below the top, of the past, or not in charge"
    r = next(n for n, rx in ROLES if rx.search(x)) if ANY.search(x) else None
    if not r: return None, "a post below the top, of the past, or not in charge"
    m = re.search(r"\b([A-Za-z]\w+)[ -]+(?:Director|DIRECTOR|director)\b", s)
    if r == "Director" and m and flat(m[1]) in own: return None, "a post below the top, of the past, or not in charge"      # "Construction Director" at MMD Construction
    if re.search(rf"\b(?:[Oo]f|[Aa]t)\s+(?:the\s+)?(?:[{U}]\w*\s+)*(?:[{L}]+[{U}]\w*|[{U}]+[{L}]+[{U}]\w*)", s) and not mine2(s, firm): return None, "another organisation or a department beside the post"      # "President of Portage iQ"
    if r == "Director" and re.search(r"(?i)associ[ée]", x): return "Partner", None
    if r == "Director" and (re.search(r"(?i)\bdirector\b", x) and re.search(r"(?i)\b(?:gmbh|mbh|ag|kg|ug|mbb)\b", firm) or re.search(r"(?i)direct(?:eur|rice)", x) and re.search(r"\w{2}", ANY.sub(" ", x))): return None, "a post below the top, of the past, or not in charge"      # in a GmbH or AG "Director" is a rank; "Directeur" with any word beside it heads a department
    rest = ANY.sub(" ", x); rest = re.sub(r"(?i)\b(?:and|und|et|y|e|og|och|en|of|the|der|des|die|du|de|la|le|del|della|our|for|at|in|bei|von|co|group|company|firm|board|directors|interim|acting|executive|independent|non|member|members|chartered|qualified|since|seit|depuis|desde|dal|sole|joint|founding|senior|principal|lead|with|power|einzelvertretungsberechtigt\w*|vertretungsberechtigt\w*|alleinvertretungsberechtigt\w*|registered|licensed|architect|accountant|lawyer|solicitor|attorney|engineer|broker|cpa|cfa|mba|phd|esq|riba|mriai|she|he|him|her|they|them|corporate|supervisory|management|zarz[ąa]du|consiglio|amministrazione|consejo|administraci[óo]n|conseil|vorstands?|chief|officer|committee)\b|\b(?:19|20)\d\d\b", " ", rest)
    other = [w for w in re.findall(f"[{U}][{L}{U}&.'’-]+", rest) if len(w) > 2]
    if other: return None, "another organisation or a department beside the post"
    if r in ("Director", "President", "General manager", "Partner", "Managing director", "Chairman") and [w for w in re.findall(f"[{L}]{{4,}}", re.sub(r"(?i)\b(?:managing|statutory|sole|only|current|elected|shareholder|gesellschafter|einzelvertretung|öffentl|notary|hons|équité|with|this|firm|from|since|joint|board|founding|co)\b", " ", rest)) if w not in flat(firm).split()]: return None, "a post below the top, of the past, or not in charge"
    return r, None
def mine2(s, firm):
    """What stands after "of" or "at" is the firm's own name, whole."""
    m = re.search(r"(?i)\b(?:of|at)\s+(?:the\s+)?([^,;|]{2,60})", s); return bool(m) and (core(m[1]) == core(firm) or core(m[1]).replace(" ", "") == core(firm).replace(" ", ""))
def foreign(x, firm):
    """The post is said to be of, at or for somebody who is not this firm ("Managing Director of the Scop Biocenys")."""
    own = set(flat(re.sub(r"_\d+$", "", firm)).split()) | initials(firm)
    return any(flat(w) and flat(w).split()[0] not in own and w.lower().strip(".,") not in NOTNAME and not NOT.search(w) and not ANY.fullmatch(w) for w in FOR.findall(x))
def tail(x, firm):
    """A capital word right after the post that is neither the firm nor a department: "Executive Chairman SiliconIndia"."""
    m = None
    for m in ANY.finditer(x): pass
    own = set(flat(re.sub(r"_\d+$", "", firm)).split()) | initials(firm)
    return bool(m) and any(flat(w) and flat(w).split()[0] not in own and w.lower().strip(".,") not in NOTNAME and not NOT.search(w) and not KEEP.search(w) for w in re.findall(rf"^[\s:]*([{U}][\w&.'’-]*[{L}][\w&.'’-]*)", x[m.end():]))
def OLD(t): return bool(re.search(r"(?i)grand(?:father|mother|parents|dad)|ancestor|century|generation|his father|her father|my father", t)) or any(int(y) < time.gmtime().tm_year - 45 for y in re.findall(r"\b(1[89]\d\d|20\d\d)\b", t))
def strange(x, firm):
    """A capital word that is neither the firm, a post nor a department: "Rudolph Development" in "Owner, Rudolph Development"."""
    own = set(flat(re.sub(r"_\d+$", "", firm)).split()) | initials(firm)
    return any(len(w) > 2 and not w.isupper() and flat(w) and flat(w).split()[0] not in own and w.lower().strip(".,") not in NOTNAME and not NOT.search(w) and not KEEP.search(w) and not JOB.search(w) and not ANY.search(w) and fold(w) not in COMMON for w in re.findall(rf"[{U}][\w'’-]+", x))
ORGW = re.compile(r"(?i)\b(?:agency|company|group|firm|bank|insurance|farms?|associates|services|construction|partners|university|college|schools?|hospital|properties|realty|real estate|industries|enterprises|foundation|law|clinic|dairy|ranch|holdings|consulting|motors|electric|supply|ventures|capital|investments|development|builders|llc|inc|ltd)\.?$"); ORGC = {"bank", "state", "first", "national", "community", "the", "and", "of", "trust", "group", "company", "insurance", "savings", "federal", "citizens", "farmers", "services", "capital"}
BADH = re.compile(r"(?i)\b(?:mentors?|advis[eo]rs?|advisory|investors?|partners (?:&|and) |strategic partners|our partners|(?:our )?clients?|customers?|testimonials?|what .{2,30} say|reviews?|supporters|sponsors|ambassadors?|patrons?|references|referenzen|kundenstimmen|t[ée]moignages|testimonianze|beirat|conseillers|alumni|in memoriam|former|past)\b")
JORG = re.compile(r"(?:株式会社|㈱)[\s　]?([\u3040-\u30ff\u4e00-\u9fffA-Za-z&・ー]{2,24})|([\u3040-\u30ff\u4e00-\u9fffA-Za-z&・ー]{2,24})[\s　]?(?:株式会社|㈱)")
FOR = re.compile(rf"(?:\b(?:[Aa]t|[Oo]f|[Ff]or|bei|chez|von|der|des)\s+|@\s*)(?:[Tt]he |der |des |la |le )?([{U}][\w&.-]*)")
JOB = re.compile(r"(?i)\b(?:producer|designer|developer|engineer|architect|consultant|coach|trainer|photographer|writer|lawyer|solicitor|attorney|broker|chef|stylist|therapist|psychologist|physician|doctor|surveyor|accountant|auditor|planner|instructor|teacher|artist|strategist|programmer|scientist|researcher|speaker|adviser|advisor|officer|manager|director|president|partner|chair\w*|founder|owner|secretary|treasurer|principal|counsel|lead|head|member|c[a-z]o|provider|practitioner|technician|builder|operator|agent|therapeut\w*|berater\w*|ingenieur\w*|architekt\w*)\b")
def role(t, firm):
    """A second post beside the top one does not undo it ("Founder and Creative Producer"); a department or another organisation does ("Director, Sales", "CEO, Acme")."""
    r, why = role1(t, firm)
    if r or len(t) > 110: return r, why
    P = [x for x in re.split(r"\s*(?:,|/|\||&|\+|;|·|•| - | – | — |\band\b|\bund\b|\bet\b|\be\b(?=\s[A-Z])|\by\b(?=\s[A-Z])|\bog\b|\boch\b|\ben\b(?=\s))\s*", t.strip()) if x.strip(" .")]
    if len(P) < 2 or why in ("a post at the parent, not at this firm", "a post for a region of the world", "a post for one country or town"): return r, why
    G = [(role1(x, firm)[0], x) for x in P]; best = next((g for n, _ in ROLES for g in G if g[0] == n), None)
    if not best or not best[0]: return None, why
    if any(re.search(r"(?i)prokurist|\bppa\b", x) for x in P) or best[0] == "General manager" and re.search(r"(?i)\bvice\b", t): return None, "a post below the top, of the past, or not in charge"
    if any(re.search(r"(?i)\b(?:former|ex|past|retired|previous)\b", x) for x in P[:next(i for i, g in enumerate(G) if g is best)]): return None, "a post below the top, of the past, or not in charge"      # "Former Chairman and President"
    if any(foreign(x, firm) or tail(x, firm) for g, x in G): return None, "another organisation or a department beside the post"
    top = best[0] in ("Founder", "Owner", "Chief executive")
    for g, x in G:
        if g or JOB.search(x) and not re.search(r"(?i)\b(?:at|of|for|bei|chez|von)\s+[A-Z]", x): continue
        if KEEP.sub("", x).strip(" .") and not (top and NOT.search(x) and not strange(x, firm) and not re.search(r"(?i)\b(?:former|ex|past|retired|emeritus)\b", x)) and not (flat(x) not in PLACES and not NOT.search(x) and re.fullmatch(r"(?:[A-Z]{2,6}\.?|[A-Z]\.\s?[A-Z]\w{0,3}\.?|\(?hons\)?)", x.strip())): return None, "another organisation or a department beside the post"
    return best[0], None
# ---------- finding people
SENT = [re.compile(rf"(?:founded|established|started|created|set up|owned|run|led|owned and operated|founded and led|managed|headed)(?: (?:in|back in) (?P<y>(?:18|19|20)\d\d))?(?:,)? by (?:(?:its|our|the|company|current|husband and wife|brothers|siblings|father and son|founder|owner|president|ceo|and|&|,)\s+)*(?P<n>{TOK}(?:\s+(?:{PART}\s+)?{TOK}){{1,3}})(?:(?:,? and|,? &|,)\s+(?P<n2>{TOK}(?:\s+(?:{PART}\s+)?{TOK}){{1,3}}))?")]
LABEL = re.compile(r"(?i)^\s*((?:einzel|allein)?vertretungsberechtigte?[rn]?(?: personen)?\s*[/(]?\s*(?:gesch[äa]ftsf[üu]hrer(?:in|innen)?|vorstand)?\)?|vertreten durch(?: (?:den|die|ihre[n]?|seine[n]?))?(?: (?:gesch[äa]ftsf[üu]hrer(?:in|innen)?|vorstand))?|gesch[äa]ftsf[üu]hrer(?:in|innen)?|gesch[äa]ftsf[üu]hrung|vorstand(?:svorsitzender)?|managing directors?|directors?|board of directors|management board|legal representatives?|owner|founder|ceo|chief executive(?: officer)?|president|g[ée]rant(?:e|s)?|pr[ée]sidente?|repr[ée]sentant l[ée]gal|legale rappresentante|amministratore (?:unico|delegato)|administrador [úu]nico|representante legal|zaakvoerder|bestuur(?:der|ders)?|directie|zarz[ąa]d|prezes zarz[ąa]du|jednatel(?:é)?|[üu]gyvezet[őo]|toimitusjohtaja|vd|daglig leder|управител|генеральный директор|genel m[üu]d[üu]r|αντιπρόσωπος|trustees?)\s*(?:\([^)]{0,40}\))?\s*[:：]\s*(.{4,200})$")
CJK = [("Representative director", re.compile(r"代表取締役(?:社長|会長|頭取|副社長)?(?:執行役員)?(?:兼?CEO)?[\s:：]*([\u4e00-\u9fff々ヶ]{1,4}[\s　]?[\u4e00-\u9fff々ヶぁ-んァ-ヶ]{1,5})(?=$|[\s　(（、，,])")), ("President", re.compile(r"(?:取締役社長|社長|頭取)[\s:：　]+([\u4e00-\u9fff々ヶ]{1,4}[\s　]?[\u4e00-\u9fff々ヶぁ-んァ-ヶ]{1,5})(?=$|[\s　(（、，,])")),
 ("Legal representative", re.compile(r"(?:法定代表人|法人代表)[\s:：]+([\u4e00-\u9fff]{2,4})(?=$|[\s　(（、，,。;；|])")), ("Chairman", re.compile(r"(?:董事长|董事長)(?:兼[^\s:：]{2,8})?[\s:：]+([\u4e00-\u9fff]{2,4})(?=$|[\s　(（、，,。;；|])")), ("General manager", re.compile(r"(?:总经理|總經理|总裁|行政总裁)[\s:：]+([\u4e00-\u9fff]{2,4})(?=$|[\s　(（、，,。;；|])")),
 ("Representative director", re.compile(r"(?:대표이사|대표자|대표)(?:명|\s?성명)?[\s:：]+([\uac00-\ud7af]{2,4})(?=$|[\s(,|/])"))]
SURN = set("王李张張刘劉陈陳杨楊黄黃赵趙吴吳周徐孙孫马馬朱胡郭何林高罗羅郑鄭梁谢謝宋唐许許邓鄧冯馮韩韓曹曾彭萧蕭肖蔡潘田董袁于余叶葉蒋蔣杜苏蘇魏程吕呂丁沈任姚卢盧傅钟鍾姜崔谭譚廖范汪陆陸金石戴贾賈韦韋夏邱方侯邹鄒熊孟秦白江阎閻薛尹段雷黎史龙龍陶贺賀顾顧毛郝龚龔邵万萬钱錢严嚴覃武戚莫孔向汤湯常温溫康施文牛樊葛邢安齐齊易乔喬伍庞龐颜顏倪庄莊聂聶章鲁魯岳翟殷詹申欧歐耿关關兰蘭焦俞左柳甘祝包宁寧尚符舒阮柯纪紀梅童凌毕畢单單季裴霍涂成苗谷盛曲翁冉骆駱蓝藍路游辛靳欧管柴蒙鲍鮑华華喻祁蒲房滕屈饶饒解牟艾尤阳陽时時穆农農司卓古吉缪繆简簡车車项項连連芦蘆麦麥褚娄婁窦竇戚岑景党宫宮费費卜冷晏席卫衛米柏宗瞿桂全佟应應臧闵閔苟邬鄔边邊卞姬师師和仇栾欒隋商刁沙荣榮巫寇桑郎甄丛叢仲虞敖巩鞏明佘池查麻苑迟遲邝鄺"); CJKNOT = re.compile(r"关于|關於|我们|我們|参加|參加|座谈|会议|會議|致辞|致辭|出席|主持|带队|调研|走访|检查|签约|寄语|信箱|先后|同志|会長|社長|頭取|顧問|相談役|公司|集团|集團|有限|先生|女士|致辞|致詞|挨拶|あいさつ|メッセージ|以下|就任|会社|概要|役員|取締|人사말|인사말|소개|이사|회사|代表|介绍|简介|电话|电話|地址|邮箱|联系|报告|報告|领导|領導|讲话|出席")
TEAMH = re.compile(r"(?i)\b(?:team|leadership|management|founders?|directors|board|owners?|who we are|about us|meet|our people|equipe|équipe|über uns|geschäftsführung|vorstand)\b"); BOARDH = re.compile(r"(?i)^(?:(?:our|the|meet (?:the|our)|company|current)\s+)*(?:board(?: of (?:directors|trustees))?|board members|members of the board(?: of directors)?|directors|trustees|vorstand|gesch[äa]ftsf[üu]hrung|conseil d.administration|consejo de administraci[óo]n|consiglio di amministrazione|zarz[ąa]d|raad van bestuur|styrelse|hallitus)$")
def org_ok(n, firm): a, b = core(n or ""), core(firm); return bool(a and b) and (a == b or len(b) > 5 and a.startswith(b + " ") or len(a) > 5 and b.startswith(a + " "))
def structured(page, firm, add, miss):
    for m in re.finditer(r"(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page):
        try: d = json.loads(html.unescape(m[1].strip()) if "&quot;" in m[1] else m[1].strip())
        except ValueError: continue
        todo, n = [d], 0
        while todo and n < 4000:
            x = todo.pop(); n += 1
            if isinstance(x, list): todo += x; continue
            if not isinstance(x, dict): continue
            t = x.get("@type"); t = " ".join(t) if isinstance(t, list) else str(t or ""); nm = x.get("name"); nm = nm if isinstance(nm, str) else ""
            if re.search(r"Organization|Corporation|Business|Store|Service|Bank|Company|Agency|Attorney|Dentist", t) and not re.search(r"Review", t):
                same = org_ok(nm, firm) or org_ok(str(x.get("legalName") or ""), firm)
                for k, r in (("founder", "Founder"), ("founders", "Founder"), ("owns", None), ("employee", ""), ("employees", ""), ("member", "")):
                    for p in (x.get(k) if isinstance(x.get(k), list) else [x.get(k)]) if r is not None else []:
                        q = p.get("name") if isinstance(p, dict) else p if isinstance(p, str) else None; job = p.get("jobTitle") if isinstance(p, dict) else None; job = job if isinstance(job, str) else None
                        if isinstance(p, dict) and re.search(r"Organization|Corporation", str(p.get("@type"))): continue
                        q = name(q) if isinstance(q, str) else None; rr = role(job, firm)[0] if job else r
                        if q and rr and same: add(q, rr, f"{q}, {job or k}", "structured data")
                        elif q and rr: miss["a person of another organisation in the page's data"] += 1
            elif "Person" in t and isinstance(x.get("jobTitle"), str):
                w = x.get("worksFor"); w = w[0] if isinstance(w, list) and w else w; w = w.get("name") if isinstance(w, dict) else w if isinstance(w, str) else None; q = name(nm)
                if q and w and org_ok(w, firm):
                    r = role(x["jobTitle"], firm)[0]; r and add(q, r, f"{q}, {x['jobTitle']}", "structured data")
            todo += [v for k, v in x.items() if isinstance(v, (dict, list)) and k not in ("review", "reviews", "author", "founder", "employee", "employees", "member")]
def read(page, url, kind, firm, miss):
    """The people one page names: a list of (name, role, the exact words, how)."""
    P, got = pieces(page), []
    LEG = re.compile(rf"(?<![\w])((?:[{U}0-9][\w&.'’+-]*|&|und|and|of|für|for|de|der|e|y|et)(?:[ -]+(?:[{U}0-9][\w&.'’+-]*|&|und|and|of|für|for|de|der|e|y|et|öffentl\.)){{0,7}}[ ,]+(?:gGmbH|GmbH(?: ?& ?Co\.? ?(?:KG|KGaA))?|G\.m\.b\.H\.|mbH|AG|SE|KG|UG|Ltd\.?|Limited|LLC|L\.L\.C\.|Inc\.?|Corp\.?|plc|PLC|LLP|B\.V\.|BV|N\.V\.|S\.p\.A\.|SpA|S\.r\.l\.|Srl|SRL|S\.A\.S\.|SAS|SARL|S\.A\.|S\.L\.|AB|Oy|A/S|ApS|AS|Kft\.?|Zrt\.?|Sp\. z ?o\.? ?o\.?|s\.r\.o\.|Pty Ltd|Pvt\.? Ltd\.?|eG))(?![\w])")
    kf = core(firm); others = {}; cur = None; ownat = {}; exact = None; jc = collections.Counter(flat(a or b) for p in P for a, b in JORG.findall(p["t"][:400])); jtop = jc.most_common(1)[0][0] if jc else None
    def mine_(o): c = core(o); return c == kf or f" {kf} " in f" {c} " or f" {c} " in f" {kf} " and len(c) > 5 or "".join(w for w in c.split() if w not in PLACES) in initials(firm) or c.replace(" ", "") == kf.replace(" ", "")
    def add(n, r, words, how, at=None):
        if not known(n) and (set(flat(n).split()) <= set(kf.split()) or flat(n).split()[0].startswith(kf.replace(" ", "")[:12]) and len(kf) > 11): miss["the firm's own name, not a person's"] += 1; return
        if at is not None and (sect[at] or kind in ("home", "about") and any(re.match(r"\s*[“„«\"”»]", x["t"]) and len(x["t"]) > 40 for x in good[max(0, at - 3):at + 3])): miss["names in testimonials, news, clients or authors"] += 1; return
        if at is not None and others.get(at): miss["the post belongs to another company named on the page"] += 1; return
        got.append({"at": at, "kind": kind, "name": n, "role": r, "words": re.sub(r"\s+", " ", words).strip()[:220], "how": how, "page": url})
    sect = {}; good = []
    structured(page, firm, add, miss)
    good = [p for p in P if not p["bad"] and not p["nav"] and not (p["foot"] and len(p["t"]) < 200 and not re.search(r"[:：]", p["t"]))]; N = [name(p["t"]) if len(p["t"]) <= 60 else None for p in good]; used = set()
    miss["names in testimonials, news, clients or authors"] += sum(1 for p in P if p["bad"] and len(p["t"]) <= 60 and name(p["t"]))
    b = False
    for i, p in enumerate(good):      # under a heading about mentors, advisers, investors, clients or what people say, nobody runs the firm
        if p["h"] and not N[i]: b = bool(BADH.search(p["t"])) and len(p["t"]) < 60
        sect[i] = b
    near = [False] * len(good); on = 0   # on the home page a card counts only under a heading about the people who run the firm
    for i, p in enumerate(good):
        if re.search(TEAMH, p["t"]) and len(p["t"]) < 70: on = 60
        elif p["h"] and p["h"] <= 2 and not N[i]: on = 0
        near[i] = on > 0; on -= 1
    posted = set(); here = lambda i: kind in ("team", "about", "legal") or near[i]
    for i, p in enumerate(good):   # the last company named above each piece, and whether it is another one
        m = [x[1] for x in LEG.finditer(p["t"][:400])] if len(p["t"]) < 400 else []; m = [x for x in m if kind == "legal" or p["h"] or len(x) >= .5 * len(p["t"])]      # in a biography other firms are only mentioned
        if m: cur = None if any(mine_(x) for x in m) else m[-1]; exact = i if any(core(x) == kf for x in m) else None
        elif p["h"] and p["h"] <= 2 and re.search(TEAMH, p["t"]): cur = None
        others[i] = cur; ownat[i] = exact
    mypost = lambda i: bool(i and N[i - 1] and not good[i]["h"] and re.fullmatch(r"(?i)gesch[äa]ftsf[üu]hrung|vorstand|direction|direzione", good[i]["t"].strip(" :")))      # "Management" under one person's name is that person's post, not the head of a list
    J = [bool(len(p["t"]) <= 110 and not N[i] and not (re.search(r"[:：]\s*$", p["t"]) and i + 1 < len(good) and N[i + 1]) and (POSTS.search(p["t"]) or ANY.search(p["t"])) and (not BOARDH.match(p["t"].strip(" :")) or mypost(i)) and not re.search(r"[.!?]\s+[A-Z]|\b(?:is|was|are|has|have|will|our|we)\b", p["t"])) for i, p in enumerate(good)]
    skip = lambda i: len(good[i]["t"]) <= 24 and not re.search(r"[a-z]{4,}", good[i]["t"])      # letters after a name, a dash, a bar
    def side(i, d):
        j = i + d
        if 0 <= j < len(good) and not N[j] and not J[j] and skip(j): j += d
        return j if 0 <= j < len(good) and N[j] and abs(good[j]["b"] - good[i]["b"]) <= 12 else None
    def elsewhere(t):
        if re.match(rf"(?:at|of|with|bei|chez) (?:the )?[{U}]", t) and len(t) < 80: return not mine_(re.sub(r"^\w+ (?:the )?", "", t))
        return len(t) < 60 and len(t.split()) < 9 and bool(re.match(f"[{U}]", t)) and (bool(LEG.search(t)) or bool(ORGW.search(t))) and not mine_(t) and not set(core(t).split()) & (set(kf.split()) - PLACES - ORGC)
    left = {i: side(i, -1) for i in range(len(good)) if J[i]}; right = {i: side(i, 1) for i in left}; lo = sum(left[i] is not None and right[i] is None for i in left); ro = sum(right[i] is not None and left[i] is None for i in left)
    kn = [bool(good[i]["h"]) for i in range(len(good)) if N[i] and known(N[i])]; heads = sum(kn) >= 3 and sum(kn) >= 2 * (len(kn) - sum(kn))      # on this page the names are headings: plain words that only look like a name are not one ("Moss Adams", an employer)
    third = any(left[i] is not None and i + 1 < len(good) and not N[i + 1] and (elsewhere(good[i + 1]["t"]) or len(good[i + 1]["t"]) < 60 and mine_(good[i + 1]["t"])) for i in left)      # cards of three lines: the name, the post, and the firm where the post is
    for i in left:
        l, q = left[i], right[i]
        while l is None and q is None and i - 1 in left and left[i - 1] is not None and J[i - 1] and good[i]["b"] - good[i - 1]["b"] <= 6: l = left[i - 1]      # a second line of posts under the same name
        if l is None and q is None: continue
        if l is not None and q is not None:
            a, b = good[l], good[q]; gl, gr = good[i]["b"] - a["b"], b["b"] - good[i]["b"]; h = good[i]["h"]
            who = l if a["h"] and not h else q if h and not b["h"] else l if gl < gr else q if gr < gl else l if lo > ro else q if ro > lo else None
            if who is None: miss["the page does not say whose post it is"] += 1; continue
        else: who = l if l is not None else q
        if who == q and l is None and lo > ro + 1 or who == l and q is None and ro > lo + 1: miss["the page does not say whose post it is"] += 1; continue
        t = good[i]["t"]; posted.add(who)
        if not ANY.search(t): continue
        r, why = role(t, firm)
        if not r: miss[why] += 1; continue
        if not here(i): miss["a name and a post on a page that is not about the firm's people"] += 1; continue
        if who == q and l is None and good[q]["h"] and not good[i]["h"] and q + 1 < len(J) and J[q + 1]: miss["the page does not say whose post it is"] += 1; continue      # the heading's own post stands under it
        if who + 1 < len(good) and re.fullmatch(rf"[{L}]{{1,6}}", good[who + 1]["t"]) and good[who + 1]["b"] - good[who]["b"] <= 1: miss["a name cut in two by the page"] += 1; continue
        if heads and not good[who]["h"] and not known(N[who]): miss["words that only look like a name"] += 1; continue
        if who == l and i + 1 < len(good) and not J[i + 1] and (not N[i + 1] or third and not (i + 2 < len(good) and J[i + 2]) and not known(N[i + 1])) and (elsewhere(good[i + 1]["t"]) or third and re.match(rf"[{U}][^\d@:.!?]{{3,50}}$", good[i + 1]["t"]) and not mine_(good[i + 1]["t"])): miss["another organisation or a department beside the post"] += 1; continue
        add(N[who], r, f"{good[who]['t']} | {t}", "card", i); used |= {i, who}
    def follow(i):      # the pieces after a label, up to the next label or a higher heading
        o = []
        for k, x in enumerate(good[i + 1:i + 6]):
            if re.search(r"[:：]\s*$", x["t"]) or k and x["h"] and (not good[i + 1]["h"] or x["h"] < good[i + 1]["h"]): break
            if len(x["t"]) < 60: o.append(x)
        return o
    for i, p in enumerate(good):
        t = p["t"]
        if N[i]: continue
        # one line: "Name, post" or "Name - post"
        if len(t) <= 130 and i not in used:
            m = re.match(r"^(.{5,45}?)\s*(?:,|–|—| - |\||\()\s*(.{2,90}?)\)?$", t); n = name(m[1]) if m else None
            if n and ANY.search(m[2]):
                r, why = role(m[2], firm)
                if r and (not here(i) or kind == "home" and not known(n)): miss["a name and a post on a page that is not about the firm's people"] += 1
                elif r: add(n, r, t, "line", i); used.add(i)
                else: miss[why] += 1
                continue
            m = re.match(r"^(.{2,40}?)\s*(?:–|—|- |\|)\s*(.{5,45})$", t); n = name(m[2]) if m and ANY.search(m[1]) else None
            if n:
                r, why = role(m[1], firm)
                if r: add(n, r, t, "line", i); used.add(i); continue
        # a label in a legal notice, in one piece or with the names in the next pieces
        s = t if not re.search(r"[:：]\s*$", t) or i + 1 >= len(good) else t + " " + " , ".join(re.sub(r"\s*\([^)]{2,40}\)$", "", x["t"]) for x in follow(i))
        m = LABEL.match(s)
        if not m and len(t) > 130 and kind == "legal": m = next((x for x in (LABEL.match(y) for y in re.split(r"(?<=[.;])\s+|\s{2,}", t)) if x), None)
        if m and not NOT.search(m[1]):
            lab = re.sub(r"(?i)^(?:(?:einzel|allein)?vertretungsberechtigte?[rn]?|vertreten durch(?: (?:den|die|ihre[n]?|seine[n]?))?)\s*", "", m[1]) or m[1]; r = role(lab, firm)[0] or ("Managing director" if re.search(r"(?i)vertret", m[1]) else "Managing director" if re.search(r"(?i)managing directors", m[1]) else "Board member" if re.search(r"(?i)board|directie|bestuur|zarz|directors", m[1]) else None)
            for k, x in enumerate(re.split(r"\s*(?:,|;|/|\bund\b|\band\b|\bet\b|&|•|\||·|\by\b(?=\s+[A-Z]))\s*", m[2])):
                n = name(x)
                if not n: 
                    if k and not re.fullmatch(r"(?i)(?:dr|dipl|ing|prof|mba|ll\.?m|ceo|cfo|cto|coo|vorsitzender|sprecher|mag)[\w .-]{0,12}", x.strip()): break
                    if not k: break
                    continue
                if r: add(n, r, f"{m[1]}: {n}", "label", i)
            continue
    BL = {}
    for p in good: BL.setdefault(p["b"], []).append(p["t"])
    for t in (re.sub(r"\s+([,.;])", r"\1", " ".join(x)) for x in BL.values()):
        # a sentence about the firm itself
        if 40 < len(t) < 1500 and kind in ("home", "about", "team", "legal"):
            k = len(SENT[0].findall(t)); k and miss.update({"founded by, owned by, run by in running text (not read: too often somebody else)": k})
            for m in re.finditer(rf"(?:^|[.\s])(?P<n>{TOK}(?:\s+(?:{PART}\s+)?{TOK}){{1,3}})(?:,?\s+[A-Z][A-Z.]{{1,7}}(?=[\s,]))*,?\s+(?:is|serves as|,)\s*(?:the|our|a|currently)?\s*(?P<r>[A-Za-z&,\s-]{{3,70}}?)(?P<c>\s+of|\s+at|\s+and has|\s+and is|,|\.)\s*(?P<o>[^.]{{0,60}})", t):
                n = name(m["n"]); r, why = role(m["r"], firm) if ANY.search(m["r"]) else (None, None)
                if n and r:
                    o = re.sub(r"^the ", "", flat(m["o"])); ok = m["c"].strip() not in ("of", "at") and not re.match(rf"\s*[{U}]", m["o"]) or bool(o) and (" ".join(o.split()[:2]) == " ".join(core(firm).split()[:2]) or re.match(r"(?:company|firm|bank|business|agency|practice|clinic|group|our)\b", o) is not None)
                    if ok and not re.search(r"(?i)\b(?:former|previous)|committee", m[0]): add(n, r, m[0].strip(" ."), "sentence")
                    else: miss["another organisation or a department beside the post"] += 1
            for m in re.finditer(rf"\b(?P<w>[Oo]ur|[Tt]he company.s|[{U}][\w&.-]+(?: [{U}][\w&.-]+){{0,3}}['’]s)\s+(?P<r>[A-Za-z&, -]{{3,50}}?),?\s+(?P<n>{TOK}(?:\s+(?:{PART}\s+)?{TOK}){{1,3}})(?=[,.;]|\s+(?:is|has|and|said|leads|founded|will)\b)", t):
                n = name(m["n"]); r, why = role(m["r"], firm) if ANY.search(m["r"]) else (None, None); w = flat(re.sub(r"['’]s$", "", m["w"]))
                if n and r and (w in ("our", "the company") or w in (core(firm), flat(firm)) or core(firm).startswith(w + " ")) and not re.search(r"(?i)\b(?:former|late|first|previous|original)\b", t[max(0, m.start() - 20):m.end()]) and not (r == "Founder" and OLD(t)): add(n, r, m[0], "sentence")
    for i, p in enumerate(good):
        t = p["t"]
        m = re.fullmatch(r"([\u4e00-\u9fff])[\u4e00-\u9fff\s　]{1,4}", t)      # a Chinese card: the name, then the post
        if m and m[1] in SURN and i + 1 < len(good) and len(re.sub(r"\s", "", t)) <= 4 and not CJKNOT.search(t) and here(i):
            q = good[i + 1]["t"]; r = None if re.search(r"致辞|致辭|寄语|信箱|讲话|介绍|报告", q) else next((e for a, e in (("董事长", "Chairman"), ("董事長", "Chairman"), ("总裁", "Chief executive"), ("總裁", "Chief executive"), ("总经理", "General manager"), ("總經理", "General manager"), ("董事", "Board member")) if a in q), None)
            if len(q) <= 40 and r and not re.search(r"副|助理|前|原|秘书|秘書|代表董事会", q.split("、")[0].replace("副书记", "")) and not re.search(r"^(?:副|前|原)", q): add(re.sub(r"[\s　]+", "", t), r, f"{t} | {q}", "card")
        jo = [JORG.findall(x["t"]) for x in good[max(0, i - 3):i + 1] if len(x["t"]) < 60]; jo = [flat(a or b) for y in jo for a, b in y]      # the company named just above; another one than the page's own is somebody else's
        if jo and jtop and jo[-1] != jtop and jo[-1] != kf: continue
        for rn, rx in CJK:
            for m in rx.finditer(t if len(t) < 400 else ""):
                n = re.sub(r"[\s　]+", " ", m[1]).strip()
                if len(n.replace(" ", "")) >= (3 if re.search("代表取締役|社長|頭取", m[0]) and " " not in n else 2) and not CJKNOT.search(n): add(n, rn, m[0].strip(), "label")
        if len(t) < 30 and i + 1 < len(good) and re.fullmatch(r"代表取締役(?:社長|会長|頭取)?|代表者(?:名|氏名)?|법인대표|대표이사|대표자(?:명)?|法定代表人", t.strip(" :：")):
            q = re.sub(r"^(?:代表取締役)?(?:社長|会長|頭取)?(?:執行役員)?[\s　]*", "", good[i + 1]["t"]).strip()
            if re.fullmatch(r"[\u4e00-\u9fff々ヶ]{1,4}[\s　]?[\u4e00-\u9fff々ヶぁ-んァ-ヶ]{1,5}|[\uac00-\ud7af]{2,4}", q) and not CJKNOT.search(q): add(re.sub(r"[\s　]+", " ", q), "Representative director", f"{t} {q}", "label")
    # a list under the heading "Board of directors": the names alone, each with a first name found in official registers
    for i, p in enumerate(good):
        h = p["t"].strip(" :"); mh = re.match(r"(?i)^(.{2,50}?)[\s'’s]*\s((?:board of (?:directors|trustees)|board members|directors|trustees))$", h) if p["h"] else None
        if mh and set(flat(mh[1]).split()) <= set(flat(firm).split()) | {"our", "the", "meet", "current", "company", "bank", "s", "and", "executive", "management"}: h = mh[2]
        if not BOARDH.match(h) or not (p["h"] or len(p["t"]) < 45) or mypost(i): continue
        if kind not in ("team", "about", "legal"): continue
        B = []; gap = 0
        for j in range(i + 1, min(i + 90, len(good))):
            q = good[j]
            if N[j]: B.append(j); gap = 0; continue
            if q["h"] and (not p["h"] or q["h"] <= p["h"]) and not re.match(r"(?i)^(?:chair|president|director|secretary|treasurer)", q["t"]): break
            if BOARDH.match(q["t"].strip(" :")) or re.search(r"(?i)^(?:(?:senior |executive |our )?(?:management|leadership|officers?|staff|team)(?: team)?)$", q["t"].strip(" :")): break
            if not (J[j] or B and skip(j)): gap += 1      # one line may stand between the heading and the first name, nothing between the names: where there is, it may be each person's own work
            if gap > (0 if B else 1): break
        sure = [j for j in B if known(N[j])]
        if len(B) >= 3 and len(sure) >= .6 * len(B):
            for j in B:
                if j in used: continue
                if j in posted: miss["on a board list, but the person's own post is another"] += 1; continue
                if not known(N[j]): miss["on a board list, but the first name is not known"] += 1; continue
                if good[j]["h"] == good[B[0]]["h"]: add(N[j], "Trustee" if re.search(r"(?i)trustee", p["t"]) else "Managing director" if re.search(r"(?i)^gesch", h) else "Board member", f"{p['t']}: {good[j]['t']}", "list")
        elif len(B) >= 3: miss["a list under a board heading that does not read as people"] += len(B)
    several = {g["at"] for g in got if g["how"] == "label"}
    if len(several) >= 3:      # a notice for several companies: only the names that stand under this very firm
        n = len(got); mine1 = {min(a for a in several if ownat.get(a) == o) for o in {ownat.get(a) for a in several} - {None}}; got = [g for g in got if g["how"] != "label" or g["at"] in mine1]; miss["a legal notice for several companies"] += n - len(got)
    for g in got: g.pop("at", None)
    return got, P
# ---------- does the site belong to this firm
def proof(texts, page0, firm, number, town, host, official=None):
    """(proven, how). texts: every page read as plain text; the site's owner is taken from the copyright line, the structured data and the site's own name."""
    firm = re.sub(r"_\d+$", "", firm); T = " \n ".join(texts); F = " " + same(re.sub(r"\b([a-z]) (?=[a-z]\b)", r"\1", flat(T))) + " "; full = same(re.sub(r"\b([a-z]) (?=[a-z]\b)", r"\1", flat(re.split(r"\s[-–|]\s", firm)[0] if re.search(r"(?i)\b" + FORMS + r"\.?\s[-–|]\s", firm) else firm))); tight = re.search(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", full); k = core(re.split(r"\s[-–|]\s", firm)[0] if re.search(r"(?i)\b" + FORMS + r"\.?\s[-–|]\s", firm) else firm); owners = []
    for t in texts:
        for m in re.finditer(r"(?:©|\(c\)|copyright)\s*(?:©|\(c\)|copyright)?\s*(?:by\s*)?(?:(?:19|20)\d\d(?:\s*[-–]\s*(?:(?:19|20)\d\d|present))?)?[\s,.:|-]*(?:by\s+)?([^\n|©•·]{2,80})", t, re.I):
            o = re.split(r"(?i)\s*(?:\. |all rights|alle rechte|tous droits|todos los|tutti i|\bp\.? ?iva|privacy|terms|site by|website by|designed|powered|\d{4})", m[1])[0].strip(" .,-–|"); o and owners.append(o)
    for m in re.finditer(r'"legalName"\s*:\s*"([^"]{3,90})"', page0): owners.append(html.unescape(m[1]))
    legal = [o for o in owners if re.search(r"(?:^| )" + FORMS + r"$", flat(o)) and flat(o) != core(o)]; kt = k.replace(" ", ""); ours = lambda o: core(o) == k or (len(kt) > 7 and core(o).replace(" ", "") == kt) or (len(k) > 7 and f" {k} " in f" {core(o)} ") or "".join(w for w in core(o).split() if w not in PLACES) in initials(firm) and (not set(core(o).split()) & PLACES or bool(set(core(o).split()) & PLACES & set(k.split()))); mine = [o for o in owners if ours(o)]; other = [o for o in legal if not ours(o)]
    kk = same(re.sub(r"\b([a-z]) (?=[a-z]\b)", r"\1", k)); full_ = full != kk and f" {full} " in F; there = lambda: bool(town) and len(flat(town)) > 2 and f" {flat(town)} " in F; asked = False
    first = k.split()[0] if k else ""; kin = {core(m[0]) for m in re.finditer(r"(?<!\w)" + re.escape(first) + r"(?: [\w]+){0,5}? (?:inc|llc|ltd|limited|corp|plc|gmbh|ag|s a|sa|nv|n v|bv|b v|spa|srl|se|ab|oy|kft|pty ltd|llp|lp)(?!\w)", F)} - {k, first} if len(first) > 3 and not tight else set(); group = len({x for x in kin if x and not x.startswith(k)}) >= 2 and not mine
    HEADF = r"(?:ag|se|plc|nv|n v|s a|sa|spa|inc|corp|holding|group)"; small = re.search(r" (ltd|llc|gmbh|bv|b v|srl|s r l|ab|as|a s|aps|oy|sas|sarl|sl|s l|kft|pty ltd|pvt ltd|sp z o o|sro|s r o|doo|d o o)$", full); sister = re.search(rf"(?<!\w){re.escape(kk)} (?:{HEADF}|{'|'.join(x for x in ("ltd", "llc", "gmbh", "bv", "srl", "ab", "aps", "oy", "sas", "kft") if x != (small[1] if small else "").replace(" ", ""))})(?!\w)", F) if small and full != kk and not tight else None
    if number:
        d = max(re.findall(r"(?:[A-Z]{2,3})?\d[\d .,/-]*[A-Z]?\d*", number.upper()) or [""], key=len); d = re.sub(r"[^0-9A-Za-z]", "", d); d = re.sub(r"^(?:HRB|HRA|KVK|NIP|CUI|VAT)", "", d); asked = len(re.sub(r"\D", "", d)) >= 5
        if len(re.sub(r"\D", "", d)) >= 6 and re.search(r"(?<![0-9])" + r"[\s.,/-]?".join(re.escape(c) for c in d.lstrip("0")) + r"(?![0-9])", T, re.I):
            if sister and not full_ or group and not full_: return False, f"its number stands on the site beside another company of the group ({(sister[0] if sister else sorted(kin)[0])[:50]})"
            return (True, "its number stands on the site") if not other or mine else (False, f"its number stands on the site, but the site's owner is {other[0][:60]}")
    if tight: full = full.replace(" ", ""); F2 = F.replace(" ", "")
    if (full != kk and f" {full} " in F) if not tight else full in F2:
        if len({x for x in kin if x and not x.startswith(k)}) >= 2 and not mine: return False, f"its legal name stands on the site beside {len(kin)} other companies of the group"
    if (full != kk and (f" {full} " in F or len(kt) > 9 and " " + full.replace(" ", "") + " " in " " + " ".join(re.sub(r"(?<=\S) (?=(?:ltd|inc|gmbh|llc|srl|spa|bv|ag|ab|plc|corp|co)\b)", "", F).split()) + " ")) if not tight else (len(full) > 5 and full in F2): return (False, f"its legal name stands on the site beside the head company of its group ({sister[0][:50]})") if sister else (False, "its legal name stands on the site, but neither its number nor its town") if asked and town and not there() else (True, "its full legal name stands on the site") if not other or mine else (False, f"its legal name stands on the site, but the site's owner is {other[0][:60]}")
    brand = re.search(r"(?is)<title[^>]*>(.*?)</title>", page0); brand = flat(html.unescape(brand[1])) if brand else ""; siten = re.search(r'(?i)property="og:site_name"\s+content="([^"]+)"', page0); siten = core(html.unescape(siten[1])) if siten else ""
    named = bool(mine) or siten == k or f" {k} " in f" {brand} "
    if named and there() and not other and not group and (not asked or len(host.rsplit(".", 1)[-1]) == 2 and not host.endswith(".eu")): return True, "its name is the site's name, and its town stands on the site"
    if official and "notice" not in official and not [o for o in other if set(core(o).split()) & {w for w in k.split() if len(w) > 3}] and (named or siten and k.startswith(siten + " ") or any(k.startswith(core(o) + " ") and " " in core(o) for o in owners)): return True, f"{official} gives this address for the firm, and the site carries its name"
    if named: return False, "the site carries the name, but neither the full legal name, the number nor the town" if not other else f"the site's owner is {other[0][:60]}"
    return False, "the site does not show this firm's name"
# ---------- fetching: robots first, one page a second, never a second address when refused
CACHE = __import__("os").environ.get("LEADERS_CACHE")   # tests only: a page is fetched once
def get(url, last, limit=SIZE):
    if CACHE:
        import gzip, hashlib, os; f = f"{CACHE}/{hashlib.sha1(url.encode()).hexdigest()}.json.gz"
        if os.path.exists(f): return tuple(json.load(gzip.open(f, "rt")))
        r = fetch(url, last, limit); q = gzip.open(f, "wt"); json.dump(r, q); q.close(); return r
    return fetch(url, last, limit)
def fetch(url, last, limit=SIZE):
    w = 1.0 - (time.time() - last[0]); w > 0 and time.sleep(w); r = subprocess.run(["curl", "-sS", "--compressed", "-m", "15", "--max-filesize", str(limit), "-A", UA, "-H", "Accept: text/html,application/xhtml+xml;q=0.9,*/*;q=0.5", "-D", "-", url], capture_output=True); last[0] = time.time(); raw = r.stdout
    code, head = 0, {}
    while raw[:5] == b"HTTP/":
        h, _, raw = raw.partition(b"\r\n\r\n"); L_ = h.decode("latin1").split("\r\n"); code = int(L_[0].split()[1]); head = {x.split(":", 1)[0].lower(): x.split(":", 1)[1].strip() for x in L_[1:] if ":" in x}
    cs = re.search(r"charset=[\"']?([\w-]+)", head.get("content-type", "")) or re.search(r"<meta[^>]+charset=[\"']?([\w-]+)", raw[:3000].decode("latin1"), re.I)
    try: body = raw.decode(cs[1] if cs else "utf-8", "replace")
    except LookupError: body = raw.decode("utf-8", "replace")
    return code, head, body
CHECK = re.compile(r"(?i)<title[^>]*>\s*(?:just a moment|one moment|attention required|access denied|checking your browser|please wait|security check|are you (?:a )?(?:human|robot)|verify(?:ing)? you|robot challenge|bot (?:check|verification)|captcha|ddos-guard|request rejected|403 forbidden)")   # a page that asks whether a person is reading: that is a refusal
PAGE = {"team": 0, "legal": 1, "about": 1, "home": 3}; base = lambda h: re.sub(r"^www\d?\.", "", h.lower())
WANT = [("legal", 9, r"impressum|imprint|legal[-_ ]?(?:notice|info|mention)|mentions?[-_ ]l[ée]gales?|aviso[-_ ]legal|note[-_ ]legal|colofon|disclosure|offenlegung"), ("team", 12, r"leadership|management[-_ ]?(?:team|board|and|structure)|our[-_ ]management|/management(?:/|\.\w+)?(?: |$)|^management$|executives|executive[-_ ](?:team|officers|management|leadership|board|committee)|board[-_ ](?:of|members)|our[-_ ]board|\bboard(?:/|\.\w+)?(?: |$)|directors|vorstand|gesch(?:ä|ae)ftsf(?:ü|ue)hr|governance|direction|organi[-_ ]sociali|consejo|zarz(?:ą|a)d|trustees|役員|经营团队|管理团队|임원"), ("team", 10, r"\bteam\b|our[-_ ]people|people|who[-_ ]we[-_ ]are|\bstaff\b|meet[-_ ]|equipe|équipe|equipo|squadra|founder|owner|zesp(?:ó|o)(?:ł|l)|medewerkers"), ("about", 8, r"about|über[-_ ]?uns|ueber[-_ ]?uns|a[-_ ]propos|qui[-_ ]sommes|chi[-_ ]siamo|qui(?:é|e)nes|sobre|over[-_ ]ons|om[-_ ]o(?:ss|s)\b|o[-_ ]nas|company|profile|corporate|history|our[-_ ]story|unternehmen|azienda|empresa|会社概要|公司简介|关于|회사소개|yritys|за[-_ ]нас"), ("contact", 4, r"contact|kontakt|contatti|contacto|yhteys|контакт|联系|アクセス|お問い合わせ"), ("privacy", 3, r"privacy|datenschutz|terms|conditions|cookies|tietosuoja|개인정보")]
AVOID = re.compile(r"(?i)\.(?:pdf|jpe?g|png|gif|zip|docx?|xlsx?|pptx?|mp4|svg|ics)(?:$|\?)|/(?:blog|news|press|journal|learn|resources|events?|careers?|jobs?|case-stud|portfolio|product|shop|cart|login|account|tag|category|author|search)s?(?:/|$|\?)|mailto:|tel:|javascript:|/feed|wp-json|investor|asset-management|cash-(?:flow-)?management|wealth-management|property-management|risk-management|waste-management|project-management|onboarding|dashboard|keyboard|board-?(?:game|room)|clipboard|billboard")
def links(page, here, host):
    out = {}
    for m in re.finditer(r"(?is)<a\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>(.*?)</a>", page):
        h = re.search(r"(?i)\bhref\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", m[1])
        if not h: continue
        try: u = up.urljoin(here, html.unescape(h[1].strip("\"' "))).split("#")[0]; p = up.urlsplit(u)
        except ValueError: continue
        if "foundation" in p.path.lower() + (m[2] if len(m[2]) < 200 else "").lower() and "foundation" not in host: continue      # a bank's charity has a board of its own
        if p.scheme not in ("http", "https") or base(p.netloc) != host or AVOID.search(u): continue
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(m[2]))).strip()[:60]; s = f"{up.unquote(p.path)} {t}"
        if re.search(r"(?i)/(?:19|20)\d\d/", p.path): continue
        a, z = (re.match(r"/([a-z]{2})(?:[-_][a-zA-Z]{2})?(?=/|$)", x) for x in (p.path, up.urlsplit(here).path)); tongue = a and (not z or a[1] != z[1])
        for kind, w, rx in WANT:
            if re.search(r"(?i)" + rx, s): w2 = w - .7 * max(0, p.path.strip("/").count("/") - 1) - (2 if len(t) > 40 else 0) + (1.5 if re.search(r"(?i)^(?:[\w' ]{0,12})?(?:" + rx + r")[\w' ]{0,14}$", t) else 0); k = u.rstrip("/"); out[k] = max(out.get(k, (0, "")), (w2 - 4 * bool(tongue), kind)); break
    return out
def leaders(firm, country, site, number=None, town=None, names=(), official=None):

    miss = collections.Counter(); last = [0.0]; site = re.sub(r"^\s*(?:https?://)?", "", site.strip()).split("/")[0]; host = base(site); R = {"firm": firm, "site": site, "pages": [], "people": [], "proven": False}; rules = {}; no = []      # no: a refusal (401, 403, 429) anywhere ends the visit; no second address is tried
    def allowed(u):
        p = up.urlsplit(u); o = f"{p.scheme}://{p.netloc}"
        if o not in rules:
            c, h, b = get(o + "/robots.txt", last, 400_000)
            if c in (301, 302, 307, 308) and h.get("location"): c, h, b = get(up.urljoin(o + "/robots.txt", h["location"]), last, 400_000)
            q = rp.RobotFileParser(); c = 403 if c == 200 and CHECK.search(b[:20_000]) else c
            if c == 200 and "<html" not in b[:600].lower(): q.parse(b.splitlines())
            elif c in (401, 403, 429): q = None; no.append(o)
            elif c >= 500: q = None      # the server is down: this address is not read
            elif c == 0: q = 0
            else: q.parse([])
            rules[o] = q
        return bool(rules[o]) and rules[o].can_fetch(BOT, u)
    def page(u):   # follows at most 4 steps, asking the rules of every new site first
        for _ in range(5):
            if not allowed(u): return None, u, "no answer" if rules.get("{0.scheme}://{0.netloc}".format(up.urlsplit(u))) == 0 else "robots.txt or the site refuses programs"
            c, h, b = get(u, last)
            if c in (301, 302, 303, 307, 308) and h.get("location"): u = up.urljoin(u, h["location"]).split("#")[0]; continue
            if c in (401, 403, 429) or c == 200 and len(b) < 60_000 and CHECK.search(b[:20_000]): no.append(u); return None, u, "robots.txt or the site refuses programs"
            if c != 200: return None, u, f"answered {c or 'nothing'}"
            return (b, u, None) if "html" in h.get("content-type", "html") else (None, u, "not a page")
        return None, u, "too many steps"
    b = why = None
    for u in ([f"https://{site}/", f"https://www.{host}/"] if not site.startswith("www.") else [f"https://{site}/"]) + [f"http://{site}/"]:
        b, at, why = page(u)
        if b or no or why and "refuses" in why and rules.get("{0.scheme}://{0.netloc}".format(up.urlsplit(at))) is not None: break
    if not b: R["status"] = why or "the site shows no text without a browser"; return R
    first = host; host = base(up.urlsplit(at).netloc); R["site"] = host; page0 = b; path = up.urlsplit(at).path.rstrip("/"); inside = path if host != first and path.count("/") >= 1 and not re.fullmatch(r"/[a-z]{2}(?:[-_][a-zA-Z]{2})?|/home\w*|/index\.\w+|/default\.\w+", path) else None   # the address leads to one page of somebody else's site: only that page speaks about the firm
    texts = []; found = []; todo = {}; seen = set()
    def take(b, u, kind):
        g, P = read(b, u, kind, firm, miss); texts.append("\n".join(p["t"] for p in P)); found.extend(g); R["pages"].append(u); seen.add(u.rstrip("/"))
        for k, v in links(b, u, host).items():
            if inside and not up.urlsplit(k).path.startswith(inside) and v[1] in ("team", "about"): continue
            if k not in seen: todo[k] = max(todo.get(k, (0, "")), v)
    take(b, at, "about" if inside else "home"); n = 0; kinds = collections.Counter()
    if len(" ".join(texts)) < 200 and not todo: R["status"] = "the site shows no text without a browser"; return R
    while n < MAXPAGES and todo and not no:
        def rank(k): w, kd = todo[k]; return w - 5 * (kd in ("legal", "contact", "privacy") and kinds[kd] > 0) - 2.5 * kinds[kd] * (kd in ("team", "about")) + (6 if n >= MAXPAGES - 2 and kd in ("legal", "contact", "privacy") and not kinds[kd] and not proof(texts, page0, firm, number, town, host, official)[0] else 0)
        k = max(todo, key=rank); w, kd = todo.pop(k)
        if k in seen: continue
        b, u, why = page(k); n += 1; seen.add(k)
        if b and base(up.urlsplit(u).netloc) == host and u.rstrip("/") not in {x.rstrip("/") for x in R["pages"]}: kinds[kd] += 1; take(b, u, kd)
    R["proven"], R["proof"] = proof(texts, page0, firm, number, town, host, official)
    for x in names: 
        if not R["proven"]:
            a, c = proof(texts, page0, x, number, town, host, official)
            if a: R["proven"], R["proof"] = a, c + f" ({x})"
    if miss["a post for a region of the world"] and not re.search(r"(?i)\b(?:plc|ag|se|inc|corp(?:oration)?|holdings?|group|nv|n\.v\.|s\.?p\.?a|s\.a)\b\.?", firm): miss["the site of a world-wide group: its posts are not this firm's"] += len(found); found = []
    hn = re.sub(r"[^a-z0-9]", "", host.rsplit(".", 1)[0]); wd = [w for w in core(firm).split() if len(w) > 2 and w not in PLACES and w not in ORGC]
    um = [w for w in flat(re.sub(r"[äÄ]", "ae", re.sub(r"[öÖøØ]", "oe", re.sub(r"[üÜ]", "ue", firm)))).split() if len(w) > 2 and w not in PLACES and w not in ORGC]
    if R["proven"] and not (official and "regulator" in official) and wd and not any(w[:5] in hn for w in wd + um) and not any(i in hn for i in initials(firm) if len(i) > 1) and re.search(r"[a-z]", core(firm)):      # the site is called something else: a group's or a brand's site; only a legal notice speaks of this firm
        n = len(found); found = [g for g in found if g["how"] == "label" and g["kind"] == "legal"]
        if n > len(found): miss["the site has another name than the firm: only its legal notice is used"] += n - len(found)
    own = set(flat(re.sub(r"_\d+$", "", firm)).split()) & PLACES - {"international", "european"}; tl = re.search(r'(?is)<title[^>]*>(.*?)</title>', page0)
    if own and (len(host.rsplit(".", 1)[-1]) > 2 or host.endswith(".eu")) and not own & set(flat(host + " " + (tl[1] if tl else "")).split()):      # "X Nederland B.V." on x.com: the people pages speak of the parent; only a legal notice is this firm's
        n = len(found); found = [g for g in found if g["how"] == "label" and g["kind"] == "legal"]
        if n > len(found): miss["a post at the parent, not at this firm"] += n - len(found)
    ORDER = [n for n, _ in ROLES] + ["Representative director", "Legal representative", "Runs the firm"]; D = {}
    for g in found:
        if g["role"] == "Founder": miss["a founder with no post of today beside it"] += 1; continue
        if g["role"] == "Partner" and not PARTNERSHIP.search(firm): miss["a partner, but the firm is not a partnership"] += 1; continue
        k = flat(g["name"]); q = D.get(k)
        if not q or ORDER.index(g["role"]) < ORDER.index(q["role"]): D[k] = {**g, "also": (q or {}).get("also", [])}
        if q and g["role"] != q["role"]: D[k]["also"] = sorted(set(D[k].get("also", []) + [q["role"], g["role"]]) - {D[k]["role"]})
    per = collections.Counter(g["page"] for g in D.values())
    J = [g for g in D.values() if g["role"] == "Representative director"]; first = min((PAGE.get(g["kind"], 5) for g in J), default=0)      # Japan: the company's own page is newer than the name under the privacy notice
    for g in J:
        if PAGE.get(g["kind"], 5) > first: miss["an older name on a second page"] += 1; D.pop(flat(g["name"]), None)
    for top in ("Chief executive", "President", "Chairman"):   # two heads: the page with the firm's people decides; where it cannot, none is given
        H = [g for g in D.values() if g["role"] == top]
        if len(H) > 1 and not all(re.search(r"(?i)\bco-?\s?(?:ceo|chief|president|chair|founder)", g["words"]) for g in H):
            w = {id(g): (PAGE.get(g["kind"], 5), -min(per[g["page"]], 3)) for g in H}; best = min(w.values()); keep = [g for g in H if w[id(g)] == best]
            for g in H:
                if len(keep) > 1 or g is not keep[0]: miss[f"two people called {top.lower()} on one site"] += 1; D.pop(flat(g["name"]), None)
    C = collections.Counter(g["role"] for g in D.values() if g["how"] != "label")
    for r, most in (("Managing director", 4), ("Chief executive", 2), ("President", 2), ("Director", 12), ("General manager", 3), ("Chairman", 2), ("Owner", 6), ("Founder", 6)):
        if C[r] > most: miss[f"{r}: a rank held by {C[r]} people, not the head"] += C[r]; D = {k: v for k, v in D.items() if v["role"] != r}
    R["people"] = sorted(D.values(), key=lambda g: ORDER.index(g["role"])); R["left_out"] = dict(miss); R["status"] = "read"; return R
if __name__ == "__main__":
    a = sys.argv[1:]; print(json.dumps(leaders(a[0], a[1], a[2], *(a[3:5])), ensure_ascii=False, indent=1))
