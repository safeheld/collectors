"""What resolve_thin.py and measure_thin.py share: how a record's name and place are read, and which links name a director or an owner. A place is only ever compared where both records give one."""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import norm
from legalname import legal, script_key
from states import ST
OWN = {"controls", "holds_shares", "beneficial_owner_of"}
CA = {"ALBERTA": "AB", "BRITISH COLUMBIA": "BC", "MANITOBA": "MB", "NEW BRUNSWICK": "NB", "NEWFOUNDLAND AND LABRADOR": "NL", "NEWFOUNDLAND": "NL", "NOVA SCOTIA": "NS", "ONTARIO": "ON", "PRINCE EDWARD ISLAND": "PE", "QUEBEC": "QC", "SASKATCHEWAN": "SK", "NORTHWEST TERRITORIES": "NT", "NUNAVUT": "NU", "YUKON": "YT"}
STATES = {"US": {**ST, **{v: v for v in ST.values()}}, "CA": {**CA, **{v: v for v in CA.values()}}}
POST = {"US": r"\b(\d{5})(?:-?\d{4})?\b", "CA": r"\b([A-Z]\d[A-Z] ?\d[A-Z]\d)\b", "GB": r"\b([A-Z]{1,2}\d[A-Z0-9]? ?\d[A-Z]{2})\b", "NL": r"\b(\d{4} ?[A-Z]{2})\b", "JP": r"\b(\d{3}-?\d{4})\b", "DE": r"\b(\d{5})\b", "AU": r"\b(\d{4})\b", "CH": r"\b(\d{4})\b"}; POST = {c: re.compile(p) for c, p in POST.items()}
def land(e): return str(e.get("country") or "")[:2].upper()
def post(c, z):
    z = str(z or "").upper(); m = POST[c].findall(z) if c in POST else []; return re.sub(r"\W", "", m[-1]) if m else ""
def states(c, e):   # every state or province the record itself speaks of: its register, where it was formed, its address
    S = STATES.get(c)
    if not S: return set()
    out = {S.get(" ".join(norm(x))) for x in (str(e.get("country") or "")[3:], e.get("region"), e.get("state"), e.get("formed_in")) if x}
    out |= {S.get(m) for x in e.get("ids") or [] for m in re.findall(rf"^{c}-([A-Z]{{2}})[:-]", str(x))}
    if e.get("address"): t = " ".join(norm(e["address"])); out |= {v for k, v in S.items() if len(k) > 2 and re.search(rf"\b{k}\b", t)}
    return out - {None}
def town(e): return " ".join(norm(e.get("city"))) if e.get("city") else ""
def names(c, e):   # (name without its legal form, legal form) of each name the record gives
    out = set()
    for n in {e.get("name"), e.get("name_local"), e.get("name_en")} - {None, ""}:
        k = script_key(c, n)
        if k: out.add((k, None)); continue
        b, f = legal(c, n)
        if b and len(b) >= 3: out.add((f"{c}|{b}", f))
    return out
from legalname import _of, words, other_script, JOIN
ORG = re.compile(r"\b(BANK|BANCORP|CREDIT UNION|TRUST|CHURCH|FOUNDATION|ASSOCIATION|UNIVERSITY|COLLEGE|SCHOOL|HOSPITAL|INSURANCE|ASSURANCE|FUND|SOCIETY|COUNCIL|AUTHORITY|INSTITUTE|MINISTRIES|COMMITTEE|STIFTUNG|SPARKASSE|BANQUE|CAISSE|ENTERPRISES|INDUSTRIES|HOLDINGS|PARTNERS|SERVICES|SOLUTIONS|SYSTEMS|TECHNOLOGIES|GROUP)\b")
US_FORM = {"PLLC": "PLLC", "PC": "PC", "PA": "PA", "LLLP": "LLLP", "PLLP": "PLLP"}
def body(c, n):
    """The name word for word, with only its legal form read out and "and" or a leading "the" let go: "A & S Plumbing, L.L.C." and "A and S Plumbing LLC" are one, "S Plumbing LLC" is another. Unlike legalname.legal, one-letter words and "company" inside the name stay.
    Gives (name, legal form) or None. A name without a form counts only where a word in it says that it is an organisation, never a person's."""
    if other_script(n): k = script_key(c, n); return (k[3:], "=") if k else None   # compared as written, form included
    w = words(n)
    if len(w) > 1 and w[0] == "THE": w = w[1:]
    if len(w) < 2: return None
    s = " ".join(w); s = re.sub(r"\bP L L C$", "PLLC", re.sub(r"\bP C$", "PC", re.sub(r"\bP A$", "PA", s))) if c == "US" else s; f = US_FORM.get(s.rsplit(" ", 1)[-1]) if c == "US" else None
    if f: s = s.rsplit(" ", 1)[0]
    else:
        end = _of(c)[0]
        m = end.search(s)
        if m and m.start(): f = m.lastgroup.split("_", 1)[1]; tail = re.findall(r"\b(?:CO|COMPANY|CORP|CORPORATION)\b", m.group()) if f == "LTD" and c in ("US", "CA") else []; f += "+" + tail[0][:2] if tail else ""; s = s[:m.start()].rstrip()
    j = JOIN.get(c, ()); w = s.split(); s = " ".join(x for i, x in enumerate(w) if not (x in j and 0 < i < len(w) - 1))
    if not f and not (ORG.search(s) and " " in s): return None
    return (s, f or "-") if len(s.replace(" ", "")) >= 4 else None
ZIP3 = {}
for r in "010-027 MA,028-029 RI,030-038 NH,039-049 ME,050-054 VT,056-059 VT,060-069 CT,070-089 NJ,100-149 NY,150-196 PA,197-199 DE,200-200 DC,201-201 VA,202-205 DC,206-219 MD,220-246 VA,247-268 WV,270-289 NC,290-299 SC,300-319 GA,320-339 FL,341-342 FL,344-344 FL,346-347 FL,349-349 FL,350-369 AL,370-385 TN,386-397 MS,398-399 GA,400-427 KY,430-459 OH,460-479 IN,480-499 MI,500-528 IA,530-549 WI,550-567 MN,570-577 SD,580-588 ND,590-599 MT,600-629 IL,630-658 MO,660-679 KS,680-693 NE,700-714 LA,716-729 AR,730-732 OK,733-733 TX,734-749 OK,750-799 TX,800-816 CO,820-831 WY,832-838 ID,840-847 UT,850-865 AZ,870-884 NM,885-885 TX,889-898 NV,900-961 CA,967-968 HI,970-979 OR,980-994 WA,995-999 AK".split(","):
    q, s_ = r.split(); a, b = map(int, q.split("-")); ZIP3.update({f"{i:03d}": s_ for i in range(a, b + 1)})
CAP = {"A": "NL", "B": "NS", "C": "PE", "E": "NB", "G": "QC", "H": "QC", "J": "QC", "K": "ON", "L": "ON", "M": "ON", "N": "ON", "P": "ON", "R": "MB", "S": "SK", "T": "AB", "V": "BC", "Y": "YT"}
def place(c, e):
    """(postcode, town, state of the address). In the United States and Canada the state comes from the postcode where there is one; the state in an LEI record is where the company was formed, not where it is, so it is never used as an address."""
    a = str(e.get("address") or ""); z = post(c, e.get("postcode")) or post(c, a) if c != "AU" and c != "CH" else post(c, e.get("postcode")); t = town(e)
    if c not in STATES: return z, t, ""
    S = STATES[c]; s = ZIP3.get(z[:3]) if c == "US" else CAP.get(z[:1])
    if not t and a:   # "1970 RUE SAINTE-CATHERINE OUEST,MONTREAL,QUEBEC,CANADA,H3H1M4": the town stands before its province
        p = [" ".join(norm(x)) for x in a.split(",")]; k = next((i for i in range(len(p) - 1, 0, -1) if p[i] in S), 0)
        if k and p[k - 1] and not re.search(r"\d", p[k - 1]): t = p[k - 1]; s = s or S[p[k]]
    if not s and (e.get("ev") or {}).get("src") != "gleif": s = S.get(" ".join(norm(e.get("state") or e.get("region"))))
    return z, t, s or ""
