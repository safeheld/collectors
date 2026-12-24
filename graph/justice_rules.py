"""Which company a US Justice Department release is against, and what happened to it: pleaded guilty, deferred prosecution, settled, or was charged or sued.
A company counts only where the release's own words make it the party that acted ("X Inc. has agreed to pay", "a complaint against X LLC"); victims, employers and banks that were robbed do not."""
import re
HARD = r"(?:Inc|Incorporated|LLC|L\.L\.C|Corp|Corporation|Ltd|Limited|LLP|LP|L\.P|PLC|Plc|plc|P\.C|PLLC|P\.A|S\.A\.S|S\.p\.A|S\.A\.B\. de C\.V|S\.A\. de C\.V|S\.A|A\.G|AG|N\.V|B\.V|GmbH|S\.à\.? ?r\.l|A/S|AB|SE|KG|LLLP|N\.A|Sdn\. Bhd|Co|Company)"
SOFT = r"(?:Bank|Holdings?|Group|Hospital|Medical Center|Health System|Healthcare|Pharmacy|Laboratories|University|Associates|Partners)"
W1 = r"(?:[A-Z0-9][\w&’'./+-]*|\([A-Z][\w.]*(?: [A-Z][\w.]*)?\)|&|of|and|the|de|for|du|la)"
SUF = rf"(?:{HARD}|{SOFT}(?!(?:,? (?!and\b){W1}){{0,5}},? {HARD}\b))"
NAME = re.compile(rf"\b((?:The )?[A-Z0-9][\w&’'./+-]*(?:,? {W1}){{0,8}}?,? {SUF}\b\.?(?: of (?:North |South |New |the )?[A-Z]\w+)?(?:,? (?:Inc|LLC|Ltd|LP|L\.P|N\.A|Co|Corp|S\.A|LLP|PLC)\b\.?)*)")
BAD = re.compile(r"\b(U\.S\.|United States|Department|Attorney|District|Justice|Office of|Inspector General|Internal Revenue|FBI|Bureau|Administration|Agency|Police|Sheriff|County|Court|Judge|Assistant|Special Agent|Division|Commission|Task Force|Section|Program|Medicare|Medicaid|Act|[Cc]ity of|[Tt]own of|[Vv]illage of|[Ss]tate of|[Tt]ownship|Robbery|Stole|Syndicate|Jury)\b|^\d+(?:,|\.\d\d) ")
GUILTY = r"plead(?:ed|s|ing)? guilty|pled guilty|guilty pleas?|(?:was|were|been) convicted|found guilty|(?:was|were|has been|have been) sentenced|agreed to plead"
DPA = r"deferred prosecution agreement|non-?prosecution agreement"
SETTLE = r"admitted (?:to|that)|(?:has|have)? ?(?:agreed|agrees?|agree) to (?:pay|\$|plead|enter|settle|resolve|a (?:settlement|civil)|forfeit|the entry)|will pay|(?:has|have)? ?paid|to pay|(?:has|have)? ?(?:settled|resolved)|(?:has|have)? ?(?:reached|entered into) (?:a|an) (?:settlement|agreement|consent|civil|resolution)|consent decree|was ordered to pay|were ordered to pay"
CHARGE = r"(?:was|were|has been|have been) (?:charged|indicted|sued)|(?:is|are) charged|violated"
FINED = r"(?:was|were|has been|have been|been|and) (?:also )?fined|(?:was|were|has been|have been) (?:prosecuted|penalised|ordered to pay|told to pay)|must pay|fined (?:a total of )?[£$]"
ACT = re.compile(rf"(?P<g>{GUILTY})|(?P<d>{DPA})|(?P<f>{FINED})|(?P<s>{SETTLE})|(?P<c>{CHARGE})")
AGAINST = re.compile(r"(?:complaint|lawsuit|suit|indictment|charges|information|judgment|case|action|claims|allegations|settlement|agreement|resolution|consent decree)(?: \w+){0,6} (?:against|with|by)\s+(?:\w+-based )?(?:the )?$|(?:sued|charged|indicted|alleges? that|announced that|allegations that|settled with)\s+(?:the )?$", re.I)
PERSON = re.compile(r"\b(owner|founder|president|CEO|chief|executive|employee|manager|officer|director|bookkeeper|accountant|nurse|doctor|physician|man|woman|resident|partner|agent|teller|worked|employed|employer|victim|customer|robb\w+|stole|defrauded|embezzl\w+)\b", re.I)
SOLO = re.compile(r"\b(man|woman|men|women|resident|couple|brothers?|teen|robber|felon|physician|doctor|nurse|dentist|pharmacist|employee|bookkeeper|officer|teller|attorney|lawyer|ceo|cfo|founder|owner|president|executive|manager|trader|broker|adviser|advisor|member|leader|gang|ringleader|organizer|dealer|trafficker|duo|individuals?|citizens?|national|co-conspirators?|defendants?)\b", re.I)
FIRM = re.compile(r"\b(compan(?:y|ies)|corporations?|firms?|businesses|contractors?|inc|llc|corp|ltd|bank (?:agrees|to pay|pleads|resolves|enters)|hospitals?|provider|manufacturer|chain|clinic|practice|subsidiar\w+|partnership|operator|university)\b", re.I)
GEN = set("secret global company limited liability inc llc corporation corp bank swiss health system healthcare home medical center hospital group construction water flooring towing pharmacy compounding associates partners university services service holdings laboratories lp llp ltd co plc pa pc the of and care management solutions systems enterprises industries products energy oil gas electric trucking transport food foods seafood farms farm sa texas louisiana florida california iron pipe cast international md".split())
FORM = set("company limited liability inc llc corporation corp lp llp ltd co plc pa pc the of and sa holdings group texas louisiana florida california".split())
def generic(n, most=1):
    if re.fullmatch(rf"(?:The |A )?{STATE}(?:-based)? (?:Corporation|Company|LLC|Corp\.?|Inc\.?|Limited|LP|University)", n) and "University" not in n: return True
    return _generic(n, most)
def _generic(n, most=1):   # "Water Inc." and "Liability Company" are pieces of a name, or a description, never a company
    w = [x for x in re.sub(r"[^a-z0-9 ]", " ", n.lower()).split()]; return all(x in GEN for x in w) and len([x for x in w if x not in FORM]) <= most or bool(re.fullmatch(r"(?:swiss bank|home health(?:care| care)?|health (?:system|care)|medical (?:center|group)|(?:\w+ )?limited(?: liability(?: company| corporation)?)?)s?", " ".join(w)))
ROLE = re.compile(r"\s*(?:'s )?(?:(?:Senior|Executive|former|Former|Regional|Deputy) )*(?:Vice[ -]President|President|CEO|CFO|COO|Chairman|Chief \w+|executive|employee|manager|director|Director|Manager|Employee|trader|banker|engineer|salesman|officer|Officer|Professor|professor|Student|student|Researcher|researcher|Chair|Dean|Coach|coach|Doctor|doctor|Surgeon|Nurse|nurse|Scientist|scientist|Instructor|Physician|physician)s?\b(?! and [A-Z])")
STATE = r"(?:Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|Puerto Rico|Panama|Cyprus|German|Greek|Japanese|Chinese|Canadian)"
FIRMT = re.compile(FIRM.pattern + r"|\b(business|restaurants?|retailers?|distributors?|makers?|producers?|importers?|exporters?|processors?|suppliers?|developers?|builders?|farms?|dairy|laborator(?:y|ies)|labs?|shipping|shipper|airlines?|carriers?|refiner(?:y|ies)|mills?|plants?|mines?|stores?|markets?|pharmac(?:y|ies)|centers?|agenc(?:y|ies)|funds?|entities|organizations?|dealerships?|brokerages?|exchanges?|casinos?|clinics?|practices?|utilit(?:y|ies)|landfill|landlords?|lenders?|banks?|giant|group|industries|enterprises?|holdings?|owner and (?:his|her|its|their))\b", re.I)
MONEY = re.compile(r"[£$]\s?([\d,]+(?:\.\d+)?)\s*(million|billion|bn|thousand|M|B|K)?\b", re.I)
def money(s):
    v = [float(a.replace(",", "") or 0) * {"m": 1e6, "b": 1e9, "t": 1e3, "k": 1e3}.get((u or " ")[0].lower(), 1) for a, u in MONEY.findall(s) if re.search(r"\d", a)]
    return max(v) if v else None
def clean(n):
    n = re.sub(r"^(?:On )?(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day, |^(?:On )?(?:Jan|Feb|Mar|Apr|Aug|Sept?|Oct|Nov|Dec)\. \d{1,2}(?:, \d{4})?, ", "", n)
    if re.search(r", \d\d, of ", n): return ""
    if re.search(r", \d\d,? (?:and|of) ", n): n = re.split(r", \d\d,? and ", n)[-1]   # "Christopher Domermuth, 49, and Domermuth Environmental Services LLC"
    n = re.sub(r"^(?:[A-Z][\w.]+(?: [A-Z][\w.]+)?, )?[A-Z][\w.]+(?:[ -][A-Z][\w.]+){0,2}-(?:[Bb]ased|[Hh]eadquartered) ", "", n)   # "Mobile, Alabama-based"
    n = re.sub(r"^(?:On )?\d{1,2} \w+ \d{4},? (?:the )?|^(?:the )?(?:SFO|CMA|EA|FCA) and ", "", re.sub(r"^On ", "", n)) if re.match(r"(?:On )?\d{1,2} \w+ \d{4}|(?:the )?(?:SFO|CMA|EA|FCA) and ", n) else n
    n = re.sub(r"^(?:SFO|CMA|EA) and ", "", n)
    n = re.sub(r"^(?:(?:In |On )?(?:January|February|March|April|May|June|July|August|September|October|November|December)(?: \d{1,2})?,? ?(?:\d{4})?,? )|^(?:[A-Z][\w.]+(?: [A-Z][\w.]+)?, )?(?:New York|California|Texas|Florida|Brooklyn|Together|New Jersey|Illinois),? (?:and )?", "", n)
    return re.sub(r"^(?:The|A|An|And|Of|For|In|At|Today,?|Company|Defendants?)\s+", "", re.sub(r"\s+", " ", n.replace("’", "'"))).strip(" ,")
def sentences(t):   # "Goldman Sachs (Malaysia) Sdn. Bhd." is not the end of a sentence
    out = []
    for x in re.split(r"(?<=[a-z\d)]\.)\s+(?=[A-Z“\"])", t):
        if out and re.search(r"\b(?:Inc|Ltd|Co|Corp|Sdn|Bhd|No|St|Dr|Mr|Mrs|Ms|Jr|Sr|Bros|Cos|Pte|Pty|Assoc|Mass|Calif|Fla|Tex|Conn|Pa|Va|Md)\.$", out[-1]) and not re.match(r"(?:The|In|According|This|As|Under|Today)\b", x): out[-1] += " " + x
        else: out.append(x)
    return out
GIVEN_BACK = re.compile(r"\b(?:transfers?|returns?|repatriates?|repatriation|distribut\w+|shares?|remit\w*|remission|compensat\w+)\b.{0,90}\b(?:forfeit\w*|victims?|assets|remission|recovered)\b|\bforfeited (?:assets|funds)\b.{0,60}\b(?:to|for|with)\b", re.I)
def parties(title, text, wide=False):
    """[(company name as written, what happened)]"""
    title = title.replace("’", "'"); text = text.replace("’", "'")
    if not re.search(r"plead|guilty|agree|\bpays?\b|paying|settl|resol|sentenc|convict|charg|indict|\bsue|lawsuit|complaint|\bfine|penalt|admit|consent|decree|judgment|order|prosecution|violat|reach|secur|convict|prosecut|penalis|must|guilt", title, re.I): return []
    if GIVEN_BACK.search(title) and not re.search(r"plead|convict|sentenc|charged|agrees? to|to pay\b", title, re.I): return []   # money from an old case handed to victims or to another country
    if re.match(r"(?:(?:second|third|another) )?(?:former|ex-)", title, re.I): return []
    if re.match(r"(?:two|three|four|five|six|seven|eight|nine|ten|another|\d+) (?!.*\b(?:companies|firms|corporations|banks|hospitals|contractors|subsidiaries)\b)", title, re.I): return []   # people, not a company
    subj = re.split(r"\b(?:pleads?|pled|admits?|admitted|sentenced|charged|convicted|indicted|found guilty|gets|arrested|to serve|caused)\b", title, maxsplit=1, flags=re.I)[0]
    if re.search(r"\b(?:president|owner|founder|ceo|cfo|chief \w+ officer|executive|director|manager|employee|officer|bookkeeper|accountant|therapist|coordinator|nurse|physician|doctor|partner|trader|broker|agent|man|woman|resident|consultant|engineer|salesman|representative|administrator|operator|worker|contractor)s?(?: (?:of|at|for|from|in|with|who|and)\b|\s*$)", subj, re.I) and not re.search(r"(?:&|and) (?:his |her |their |its )?(?:compan|corporation|business|firm)|\b(?:inc|llc|ltd|corp)\b[^,]*(?:,|and|&) ", subj, re.I) and not re.match(r"[A-Z][\w&.'-]+(?: [A-Z][\w&.'-]+){0,3},? (?:and|&) (?:its |their )?(?:CEO|Founder|President|Owner|Chief|Former|Executives?)", title): return []
    WHO = r"(?:president|owner|founder|ceo|cfo|chairman|chief \w+ officer|executive|director|manager|employee|officer|bookkeeper|accountant|nurse|physician|doctor|partner|trader|broker|agent|investor|shareholder|promoter|insider|professor|student|researcher|scientist|driver|customer|principal|operator|recruiter|marketer|preparer|artist|franchisee|landlord|attorney|lawyer|banker|politician|mayor|contractor)s?"
    WITH = r"(?:&|\band\b) (?:his |her |their |its |the )?(?:\w+ ){0,2}(?:compan|corporation|business|firm|clinic|practice|pharmac)"
    if re.search(r"\b(?:robber|burglar|break-?in|carjack|shooting|shooter|jackpott|hostage|murder|firearm|methamphetamine|cocaine|heroin|child porn|kidnap)", title, re.I): return []   # shops and banks in these are where it happened
    lone = subj != title and not re.search(r";|\b(?:agree|pay|paid|settle|sue|resol|admi|tanker|vessel|ships?\b|announce|reach)", subj, re.I)
    if lone and (re.search(rf"\b{WHO},? (?:of|at|for|from|in) ", subj, re.I) and not re.search(WITH, title, re.I) and not re.search(rf"\b{WHO},? (?:of|at|for|from|in) .*(?:,? and |& )", subj, re.I) or re.search(rf"\b{WHO}\s*$", subj, re.I) and not re.search(r"(?:&|,|\band\b)[^,&]{0,40}$", subj, re.I)): return []
    j = re.match(r"(?:.{0,40}\b)?jury (?:convicts|finds|indicts) (.*)", title, re.I)
    if j and re.search(rf"^(?:\S+ ){{0,4}}{WHO}\b", j[1], re.I) and not re.search(WITH, title, re.I): return []
    if SOLO.search(title) and not FIRM.search(title) and not re.match(r"[A-Z][\w&.'-]+(?: [A-Z][\w&.'-]+){0,3},? (?:and|&) (?:its |their )?(?:CEO|Founder|President|Owner|Chief|Former|Executives?|Employees?)", title): return []
    own = {m[1].lower() for m in re.finditer(r"\b([A-Z][\w&.'-]+)(?: [A-Z][\w&.'-]*){0,3}?(?: |'s )(?:Former )?(?:Professor|Student|Researcher|Employee|Scientist|Doctor|Nurse|Director|Executive|Manager|Officer|Trader|Banker|Investor|Engineer|Salesman|Coach|Dean)s?\b", title)}   # "Harvard University Professor Charged": nothing in it is against Harvard
    t = re.sub(r"^[A-Z .,'-]{3,40}\s?(?:–|—|--|-|:)\s?", "", re.sub(r"\s+", " ", text))[:3800 if wide else 1500]; out = {}
    for src, weight in ((title, 1), (t, 0)):
        for S in sentences(src)[:16 if wide else 5]:
            for m in NAME.finditer(S):
                n = clean(m.group(1)); q = n.split()
                if q and q[0].strip(",") not in title:   # a sub-heading ran into the name: start at the word the title also uses
                    j = next((i for i, w in enumerate(q) if i and w[0].isupper() and len(w) > 3 and re.search(r"\b" + re.escape(w.strip(",.")) + r"\b", title) and not re.fullmatch(HARD + "|" + SOFT, w.strip(",."))), None)
                    if j is not None and j > 1 and not generic(" ".join(q[j:]), 9) and len([w for w in q[j:] if w.lower().strip(",.") not in FORM]) > 1: n = " ".join(q[j:])
                if BAD.search(n) or len(n) < 5 or n.lower() in ("the company", "group", "bank") or generic(n) or re.match(r"(?:Former|Committed|Another|(?:Second|First|Third) (?:Company|Corporation|Bank)$|(?:President|Chief|Owners?|Chairman|Director|Founder|Vice|Vice-President|Executive Vice)\b.* (?:of|and) )", n) or n.split()[0].lower() in own and len(own) and not re.search(r"\b(?:Inc|LLC|Ltd|Corp|Bank)\b", title) or re.search(r"\bA\.G\.$", n) and re.match(r" [A-Z]", S[m.end():]) or ROLE.match(S[m.end():]): continue
                before, after = S[max(0, m.start() - 90):m.start()], S[m.end():m.end() + 600]
                a = ACT.search(after); near = after[:a.start()] if a else after[:60]
                if AGAINST.search(before) and not PERSON.search(before[-45:]):
                    k = "s" if re.search(r"settle|agreement|resol|decree", before, re.I) else "c"
                    if a and re.search(r"(?:announced|stated|said)(?: today)?,? that\s+(?:the )?$", before): k = next(x for x in "gdfsc" if a.group(x))
                elif a and not re.search(r"\b(owner|founder|president|CEO|chief \w+ officer|executive|employee|manager|director|bookkeeper|worked|employed|vice president|partner|agent|officer)s?(?: and \w+)?(?:,| of| at| for| with| in)? (?:the )?(?:\S+ ){0,3}$", before, re.I) and not re.search(r"\b(of|at|from|for|defraud\w*|by|through|to|against|called|as|using|named|with)\s+(?:the )?$", before, re.I) \
                        and not re.search(r"\b(who|whose (?:owner|president|former)|(?:his|her) (?:employer|former))\b", near):
                    k = next(x for x in "gdfsc" if a.group(x))
                    if re.search(DPA, S): k = "d"
                else: continue
                if k == "s" and re.search(DPA, S): k = "d"
                lead = re.search(r"\b" + re.escape(n.split()[0]) + r"\b", title)
                if lead and k in "sc" and re.search(r"plead(?:s|ed)? guilty|guilty plea|sentenced|convicted", title[lead.end():], re.I) and not re.match(r"(?: \S+){0,2}(?:'s|s')? (?:\S+ ){0,3}(?:subsidiar|unit|affiliate|former|employee|trader|executive|banker)", title[lead.end():], re.I): k = "g"
                if lead and k == "g" and re.match(r"(?: \S+){0,2}(?:'s|s') (?:\S+ ){0,3}(?:subsidiar|unit|affiliate)", title[lead.end():], re.I) or lead and k == "g" and re.match(r" \S+'s (?:\S+ ){0,3}(?:subsidiar|unit|affiliate)", title[lead.end():], re.I): k = "d" if re.search(DPA, t) else "s"   # its subsidiary was sentenced, not the bank itself
                if k == "s" and lead and re.search(DPA, t): k = "d"
                if k == "g" and not lead and not re.search(r"plead|pled|guilty|sentenc|convict|criminal|fine", title, re.I): continue   # an old case mentioned in passing
                if k in "gd" and not lead and not FIRMT.search(title) and not (len(near) < 28 and re.search(r"(?:^|\b(?:compan(?:y|ies)|corporations?|business(?:es)?|firms?),?\s*)$", before, re.I)): continue   # the release is about a person: a company in it is not the one convicted
                if k == "c" and re.search(r"\bto pay|\bpays?\b|\bpaid\b|agrees?\b|settle|resolv|reach|secures|obtains", title, re.I) and not re.search(r"\bsues?\b|files? (?:law)?suit|complaint|charged|indict|interven", title, re.I): k = "s"
                if k in "cs" and re.search(r"\bfined\b|sentenced to pay|ordered to pay .{0,30}fine", title, re.I) and FIRMT.search(title): k = "f"
                key = re.sub(r"\W", "", n.lower())
                if key not in out or "gdfsc".index(k) < "gdfsc".index(out[key][1]): out[key] = (n, k)
    return list(out.values())[:6]
BRANDS = {"Thames Water": "Thames Water Utilities Limited", "South West Water": "South West Water Limited", "Anglian Water": "Anglian Water Services Limited", "Southern Water": "Southern Water Services Limited", "Severn Trent": "Severn Trent Water Limited",
  "United Utilities": "United Utilities Water Limited", "Yorkshire Water": "Yorkshire Water Services Limited", "Northumbrian Water": "Northumbrian Water Limited", "Wessex Water": "Wessex Water Services Limited", "South East Water": "South East Water Limited",
  "South Staffordshire Water": "South Staffordshire Water PLC", "Affinity Water": "Affinity Water Limited", "Biffa": "Biffa Waste Services Limited"}   # how the agency's titles call the statutory water companies and one waste carrier, and the company it prosecutes
UKN = re.compile(r"\b((?:[A-Z][\w&'./+-]*|[A-Z]\.(?:[A-Z]\.)*|\d[\w-]*)(?:,? (?:[A-Z0-9][\w&'./+-]*|\([A-Z][\w .&'-]*\)|&|and|of|the)){0,7}?,? (?:Ltd|Limited|LTD|LIMITED|plc|PLC|Plc|LLP)\b)")
def ukn(n):
    n = re.sub(r"^(?:Director of |M(?:r|rs|s) [A-Z]\w+ (?:[A-Z]\w+ )?and )", "", clean(n))   # "On 3 May in Nottingham, Severn Trent Water Limited": the company is the last part
    n = re.split(r",? and \d{1,2} \w+ \d{4}, |, and (?=[A-Z])", n)[-1]; q = n.split(", ")
    return q[-1] if len(q) > 1 and len(q[-1].split()) > 1 else n
def uk_agency(authority, title, text):
    """A UK agency's announcement: [(company, what happened)]. A company counts when it is named in full in a sentence that says it was fined, prosecuted, pleaded guilty, paid a penalty or was wound up; a director's old company does not."""
    title, text = title.replace("’", "'"), text.replace("’", "'"); L = [x.strip() for x in text.split("\n") if x.strip()]; S = [y for x in L for y in sentences(x)][:22]; head = " ".join(S[:8]); out = {}
    if authority == "UK Insolvency Service":
        if not re.search(r"wound[ -]up|shut down|winding[ -]up|closed down|put into liquidation", title + " " + " ".join(S[:4]), re.I) or not re.search("public interest", text, re.I) and not re.search(r"shut down|wound[ -]up", title, re.I) or re.search(r"\b(?:creditors|update|banned|disqualif|jailed|sentenced|bankrupt)", title, re.I): return []
        for x in S[:8]:
            if not re.search(r"wound[ -]up|winding[ -]up|shut down", x, re.I): continue
            for m in UKN.finditer(x):
                if not generic(ukn(m[1])) and not BAD.search(m[1]): out.setdefault(re.sub(r"\W", "", m[1].lower()), (ukn(m[1]), "w"))
        return list(out.values())[:6]
    cma = authority == "UK Competition and Markets Authority"
    if not re.search(r"\bfine[sd]?\b|£" if cma else r"\bfine[sd]?\b|prosecut|sentenc|guilty|convict|penalt|\bpa(?:ys?|id|yment)\b|£|\bcourt\b|charit", title, re.I) or re.search(r"\baward(?:s|ed)?\b(?!.*fine)|new (?:penalt|power)|urg(?:es|ing)|reminder|warn(?:s|ing)", title, re.I): return []
    fined = re.search(r"\bfined\b|\bfines?\b|prosecut|sentenced|pleaded guilty|convicted", title + " " + head, re.I); gift = re.search(r"enforcement undertaking|charit|donat|contribut|rivers trust|wildlife trust", title + " " + head[:900], re.I) and not re.search(r"\bfined?\b|prosecut|sentenc|guilty", title, re.I)
    person = re.search(r"\b(?:man|men|woman|boss|director|farmer|angler|landowner|businessman|landlord|dealer|father|son|brothers?|trio|pair|duo|couple|criminal|gang|fisherm[ae]n)s?\b", title, re.I) and not re.search(r"\b(?:compan(?:y|ies)|firms?|business(?:es)?|and (?:his|her|their) (?:company|firm))\b", title, re.I)
    for i, x in enumerate(S):
        if not re.search(r"\bfined?\b|guilty|sentenced|ordered to pay|imposed|admitted|contribut|\bpaid\b|\bpay\b|convicted|prosecuted|penalty|donat|agreed|offered|failed|appeared", x, re.I): continue
        for m in UKN.finditer(x):
            n = ukn(m[1]); b, a = x[:m.start()], x[m.end():]
            if BAD.search(n) or generic(n) or len(n) < 6: continue
            if re.search(r"\b(?:director|owner|boss|manager|employee|driver|partner|secretary|run|owned|operated|employed|contractors?|customers?|supplier|client|tenant|landlord|worked|behalf|sold|by|from|with|to|called|named)s?(?: and \w+)?(?: of| at| for| by)?(?: the)?(?: \w+){0,2}\s*$", b, re.I) and not re.search(r"(?:imposed|penalty|undertaking|fine|prosecution|case|charges|proceedings)\b[^.]{0,60}\b(?:on|against|by|from|to|with)\s*(?:the )?$", b, re.I): continue
            act = re.search(r"^[^.;]{0,220}?\b(fined|pleaded guilty|guilty|sentenced|ordered to pay|must pay|will pay|paid|has contributed|contributed|donated|admitted|convicted|prosecuted|agreed|offered|failed|appeared|to pay)\b", a, re.I); imposed = re.search(r"(?:imposed|penalty|undertaking|fined?|prosecuted|prosecution|case)\b[^.]{0,60}$", b, re.I)
            if not (act or imposed) or person and not re.search(r"guilty|fined|sentenced|convicted|ordered to pay", (act or [""])[0] if act else "", re.I) or re.search(r"\bdirector|\bowner", a[:40]) and person: continue
            k = "s" if gift else "g" if re.search(re.escape(m[1]) + r"[^.;]{0,160}?(?:pleaded guilty|found guilty|convicted)", x) else "f" if fined or re.search("penalt", title + head[:600], re.I) else "s"
            key = re.sub(r"\W|ltd$|limited$", "", re.sub(r"\b(?:Ltd|LTD)$", "Limited", n).lower())
            if key not in out or k == "g": out[key] = (n, k)
    for b, full in BRANDS.items():
        if re.search(rf"\b{b}\b", title) and not any(b.lower().split()[0] in v[0].lower() for v in out.values()) and (fined or gift or re.search("penalt", title, re.I)): out[b] = (full, "s" if gift else "f")
    return list(out.values())[:6]
KIND = {"w": "wound_up_in_public_interest", "o": "order", "b": "debarred", "g": "guilty_plea_or_conviction", "d": "deferred_prosecution", "f": "fined", "s": "settlement", "c": "charged_or_sued"}

def uk_case(r):
    """A Serious Fraud Office case page: the companies it names in full, what happened to each, when, and how much. A company counts only where the page says that it, by name, was convicted, pleaded guilty or made an agreement."""
    t = r["text"].replace("’", "'"); L = [x.strip() for x in t.split("\n") if x.strip()]; names = {}
    for x in L:
        for m in NAME.finditer(x):
            n = clean(m.group(1))
            if not BAD.search(n) and len(n) > 5 and len(n.split()) <= 7 and not re.search(r"\b(head|director|officer|manager) of\b", n, re.I): names.setdefault(re.sub(r"\W", "", n.lower()), n)
    out = []
    for n in names.values():
        w = n.split()[0]; best = None
        for x in L:
            if not re.search(r"\b" + re.escape(w) + r"\b", x) or re.search(r"\b(former|employees?|directors?|executives?|individuals?|acquitted|not guilty|discontinu\w+|closed)\b", x, re.I): continue
            subj = re.search(r"\b" + re.escape(w) + r"\b[^;.]{0,70}?(?:pleads? guilty|pleaded guilty|pled guilty|convicted|sentenced|ordered to pay)", x) and not re.search(r"\b(head of|previously|formerly|manager|trader|worked)\b", x, re.I)
            k = "g" if subj else "d" if re.search(r"deferred prosecution agreement|\bDPA\b", x) else None
            if k and (best is None or k == best[0] and money(x) or k == "g" and best[0] == "d"):
                d = re.search(r"(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* (\d{4})", x)
                best = (k, f"{d[3]}-{'JanFebMarAprMayJunJulAugSepOctNovDec'.index(d[2]) // 3 + 1:02d}-{int(d[1]):02d}" if d else (best or (0, r["date"]))[1], money(x) or (best[2] if best else None), x[:200])
        if best: out.append((n, *best))
    return out
