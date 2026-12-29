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
