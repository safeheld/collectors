"""Which company a US Justice Department release is against, and what happened to it: pleaded guilty, deferred prosecution, settled, or was charged or sued.
A company counts only where the release's own words make it the party that acted ("X Inc. has agreed to pay", "a complaint against X LLC"); victims, employers and banks that were robbed do not."""
import re
HARD = r"(?:Inc|Incorporated|LLC|L\.L\.C|Corp|Corporation|Ltd|Limited|LLP|LP|L\.P|PLC|Plc|plc|P\.C|PLLC|P\.A|S\.A\.S|S\.p\.A|S\.A\.B\. de C\.V|S\.A\. de C\.V|S\.A|A\.G|AG|N\.V|B\.V|GmbH|S\.à\.? ?r\.l|A/S|AB|SE|KG|LLLP|N\.A|Sdn\. Bhd|Co|Company)"
SOFT = r"(?:Bank|Holdings?|Group|Hospital|Medical Center|Health System|Healthcare|Pharmacy|Laboratories|University|Associates|Partners)"
W1 = r"(?:[A-Z0-9][\w&’'./+-]*|\([A-Z][\w.]*(?: [A-Z][\w.]*)?\)|&|of|and|the|de|for|du|la)"
SUF = rf"(?:{HARD}|{SOFT}(?!(?:,? (?!and\b){W1}){{0,5}},? {HARD}\b))"
NAME = re.compile(rf"\b((?:The )?[A-Z0-9][\w&’'./+-]*(?:,? {W1}){{0,8}}?,? {SUF}\b\.?(?: of (?:North |South |New |the )?[A-Z]\w+)?(?:,? (?:Inc|LLC|Ltd|LP|L\.P|N\.A|Co|Corp|S\.A|LLP|PLC)\b\.?)*)")
BAD = re.compile(r"\b(U\.S\.|United States|Department|Attorney|District|Justice|Office of|Inspector General|Internal Revenue|FBI|Bureau|Administration|Agency|Police|Sheriff|County|Court|Judge|Assistant|Special Agent|Division|Commission|Task Force|Section|Program|Medicare|Medicaid|Act)\b")
GUILTY = r"plead(?:ed|s|ing)? guilty|pled guilty|guilty pleas?|(?:was|were|been) convicted|found guilty|(?:was|were|has been|have been) sentenced|agreed to plead"
DPA = r"deferred prosecution agreement|non-?prosecution agreement"
SETTLE = r"admitted (?:to|that)|(?:has|have)? ?(?:agreed|agrees?|agree) to (?:pay|\$|plead|enter|settle|resolve|a (?:settlement|civil)|forfeit|the entry)|will pay|(?:has|have)? ?paid|to pay|(?:has|have)? ?(?:settled|resolved)|(?:has|have)? ?(?:reached|entered into) (?:a|an) (?:settlement|agreement|consent|civil|resolution)|consent decree|was ordered to pay|were ordered to pay"
CHARGE = r"(?:was|were|has been|have been) (?:charged|indicted|sued)|(?:is|are) charged|violated"
ACT = re.compile(rf"(?P<g>{GUILTY})|(?P<d>{DPA})|(?P<s>{SETTLE})|(?P<c>{CHARGE})")
AGAINST = re.compile(r"(?:complaint|lawsuit|suit|indictment|charges|information|judgment|case|action|claims|allegations|settlement|agreement|resolution|consent decree)(?: \w+){0,6} (?:against|with|by)\s+(?:\w+-based )?(?:the )?$|(?:sued|charged|indicted|alleges? that|announced that|allegations that|settled with)\s+(?:the )?$", re.I)
PERSON = re.compile(r"\b(owner|founder|president|CEO|chief|executive|employee|manager|officer|director|bookkeeper|accountant|nurse|doctor|physician|man|woman|resident|partner|agent|teller|worked|employed|employer|victim|customer|robb\w+|stole|defrauded|embezzl\w+)\b", re.I)
SOLO = re.compile(r"\b(man|woman|men|women|resident|couple|brothers?|teen|robber|felon|physician|doctor|nurse|dentist|pharmacist|employee|bookkeeper|officer|teller|attorney|lawyer|ceo|cfo|founder|owner|president|executive|manager|trader|broker|adviser|advisor|member|leader|gang|ringleader|organizer|dealer|trafficker|duo|individuals?|citizens?|national|co-conspirators?|defendants?)\b", re.I)
FIRM = re.compile(r"\b(compan(?:y|ies)|corporations?|firms?|businesses|contractors?|inc|llc|corp|ltd|bank (?:agrees|to pay|pleads|resolves|enters)|hospitals?|provider|manufacturer|chain|clinic|practice|subsidiar\w+|partnership|operator|university)\b", re.I)
MONEY = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)\s*(million|billion|thousand|M|B|K)?\b", re.I)
def money(s):
    v = [float(a.replace(",", "") or 0) * {"m": 1e6, "b": 1e9, "t": 1e3, "k": 1e3}.get((u or " ")[0].lower(), 1) for a, u in MONEY.findall(s) if re.search(r"\d", a)]
    return max(v) if v else None
def clean(n):
    n = re.sub(r"^(?:(?:In |On )?(?:January|February|March|April|May|June|July|August|September|October|November|December)(?: \d{1,2})?,? ?(?:\d{4})?,? )|^(?:[A-Z][\w.]+(?: [A-Z][\w.]+)?, )?(?:New York|California|Texas|Florida|Brooklyn|Together|New Jersey|Illinois),? (?:and )?", "", n)
    return re.sub(r"^(?:The|A|An|And|Of|For|In|At|Today,?|Company|Defendants?)\s+", "", re.sub(r"\s+", " ", n.replace("’", "'"))).strip(" ,")
def sentences(t):   # "Goldman Sachs (Malaysia) Sdn. Bhd." is not the end of a sentence
    out = []
    for x in re.split(r"(?<=[a-z\d)]\.)\s+(?=[A-Z“\"])", t):
        if out and re.search(r"\b(?:Inc|Ltd|Co|Corp|Sdn|Bhd|No|St|Dr|Mr|Mrs|Ms|Jr|Sr|Bros|Cos|Pte|Pty|Assoc|Mass|Calif|Fla|Tex|Conn|Pa|Va|Md)\.$", out[-1]) and not re.match(r"(?:The|In|According|This|As|Under|Today)\b", x): out[-1] += " " + x
        else: out.append(x)
    return out
def parties(title, text):
    """[(company name as written, what happened)]"""
    title = title.replace("’", "'"); text = text.replace("’", "'")
    if not re.search(r"plead|guilty|agree|\bpays?\b|paying|settl|resol|sentenc|convict|charg|indict|\bsue|lawsuit|complaint|\bfine|penalt|admit|consent|decree|judgment|order|prosecution|violat|reach|secur", title, re.I): return []
    if re.match(r"(?:(?:second|third|another) )?(?:former|ex-)", title, re.I): return []
    if re.match(r"(?:two|three|four|five|six|seven|eight|nine|ten|another|\d+) (?!.*\b(?:companies|firms|corporations|banks|hospitals|contractors|subsidiaries)\b)", title, re.I): return []   # people, not a company
    subj = re.split(r"\b(?:pleads?|pled|admits?|admitted|sentenced|charged|convicted|indicted|found guilty|gets|arrested|to serve|caused)\b", title, maxsplit=1, flags=re.I)[0]
    if re.search(r"\b(?:president|owner|founder|ceo|cfo|chief \w+ officer|executive|director|manager|employee|officer|bookkeeper|accountant|therapist|coordinator|nurse|physician|doctor|partner|trader|broker|agent|man|woman|resident|consultant|engineer|salesman|representative|administrator|operator|worker|contractor)s?(?: (?:of|at|for|from|in|with|who|and)\b|\s*$)", subj, re.I) and not re.search(r"(?:&|and) (?:his |her |their |its )?(?:compan|corporation|business|firm)|\b(?:inc|llc|ltd|corp)\b[^,]*(?:,|and|&) ", subj, re.I) and not re.match(r"[A-Z][\w&.'-]+(?: [A-Z][\w&.'-]+){0,3},? (?:and|&) (?:its |their )?(?:CEO|Founder|President|Owner|Chief|Former|Executives?)", title): return []
    if SOLO.search(title) and not FIRM.search(title) and not re.match(r"[A-Z][\w&.'-]+(?: [A-Z][\w&.'-]+){0,3},? (?:and|&) (?:its |their )?(?:CEO|Founder|President|Owner|Chief|Former|Executives?|Employees?)", title): return []
    t = re.sub(r"^[A-Z .,'-]{3,40}\s?(?:–|—|--|-|:)\s?", "", re.sub(r"\s+", " ", text))[:1500]; out = {}
    for src, weight in ((title, 1), (t, 0)):
        for S in sentences(src)[:5]:
            for m in NAME.finditer(S):
                n = clean(m.group(1)); q = n.split()
                if q and q[0].strip(",") not in title:   # a sub-heading ran into the name: start at the word the title also uses
                    j = next((i for i, w in enumerate(q) if i and w[0].isupper() and len(w) > 3 and re.search(r"\b" + re.escape(w.strip(",.")) + r"\b", title) and not re.fullmatch(HARD + "|" + SOFT, w.strip(",."))), None)
                    if j is not None: n = " ".join(q[j:])
                if BAD.search(n) or len(n) < 5 or n.lower() in ("the company", "group", "bank"): continue
                before, after = S[max(0, m.start() - 90):m.start()], S[m.end():m.end() + 600]
                a = ACT.search(after); near = after[:a.start()] if a else after[:60]
                if AGAINST.search(before) and not PERSON.search(before[-45:]):
                    k = "s" if re.search(r"settle|agreement|resol|decree", before, re.I) else "c"
                elif a and not re.search(r"\b(owner|founder|president|CEO|chief \w+ officer|executive|employee|manager|director|bookkeeper|worked|employed|vice president|partner|agent|officer)s?(?: and \w+)?(?:,| of| at| for| with| in)? (?:the )?(?:\S+ ){0,3}$", before, re.I) and not re.search(r"\b(of|at|from|for|defraud\w*|by|through|to|against|called|as|using|named|with)\s+(?:the )?$", before, re.I) \
                        and not re.search(r"\b(who|whose (?:owner|president|former)|(?:his|her) (?:employer|former))\b", near):
                    k = next(x for x in "gdsc" if a.group(x))
                    if re.search(DPA, S): k = "d"
                else: continue
                if k == "s" and re.search(DPA, S): k = "d"
                lead = re.search(r"\b" + re.escape(n.split()[0]) + r"\b", title)
                if lead and k in "sc" and re.search(r"plead(?:s|ed)? guilty|guilty plea|sentenced|convicted", title[lead.end():], re.I) and not re.match(r"(?: \S+){0,2}(?:'s|s')? (?:\S+ ){0,3}(?:subsidiar|unit|affiliate|former|employee|trader|executive|banker)", title[lead.end():], re.I): k = "g"
                if lead and k == "g" and re.match(r"(?: \S+){0,2}(?:'s|s') (?:\S+ ){0,3}(?:subsidiar|unit|affiliate)", title[lead.end():], re.I) or lead and k == "g" and re.match(r" \S+'s (?:\S+ ){0,3}(?:subsidiar|unit|affiliate)", title[lead.end():], re.I): k = "d" if re.search(DPA, t) else "s"   # its subsidiary was sentenced, not the bank itself
                if k == "s" and lead and re.search(DPA, t): k = "d"
                if k == "g" and not lead and not re.search(r"plead|pled|guilty|sentenc|convict|criminal|fine", title, re.I): continue   # an old case mentioned in passing
                key = re.sub(r"\W", "", n.lower())
                if key not in out or "gdsc".index(k) < "gdsc".index(out[key][1]): out[key] = (n, k)
    return list(out.values())[:6]
KIND = {"g": "guilty_plea_or_conviction", "d": "deferred_prosecution", "s": "settlement", "c": "charged_or_sued"}
