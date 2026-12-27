"""cavan-v1: the people behind Vancouver's businesses that belong to one person: City of Vancouver, business licences since 2013 (990,000 yearly licences in two lists, renewed every month).
Open Government Licence - Vancouver (commercial use allowed, with the source named): https://opendata.vancouver.ca/pages/licence/ . Read through the city's own data interface, which its robots file allows.
The city prints a person's licence as "(Jane Smith)" or "Jane A Smith (Jane Smith)", with the trade name beside it. Taken: such a licence with a trade name that is not only the person's own name. Licences of companies name no person and are counted only.
Kept: trade name, kind, first and last year licensed, holder's name. Not kept: street, unit, number of employees. Prints counts only.   Usage: build_cavan.py [test]"""
import collections, csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
st = collections.Counter(); B = {}; API = "https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/"; PAGE = "https://opendata.vancouver.ca/explore/dataset/business-licences/"; GONE = re.compile(r"(?i)gone out|cancel|inactive|refused|withdrawn")
CORP = re.compile(r"\b(INC|INCORPORATED|LTD|LTEE|LIMITED|CORP|CORPORATION|LLC|LP|LLP|CO|COMPANY|ASSOCIATION|ASSN|SOCIETY|CHURCH|TRUST|FOUNDATION|CITY|SCHOOL|CLUB|BANK|CENTRE|CENTER|HOLDINGS|ENTERPRISES?|SERVICES?|HOTEL|BC|B C|CANADA)\b")
def holder(s):
    s = clean(s); m = re.fullmatch(r"([^()]*)\(([^()]+)\)", s)
    if not m: return None
    a, b = clean(m.group(1)).strip(" ,."), clean(m.group(2)).strip(" ,.")
    if CORP.search(" ".join(norm(s))) or re.search(r"\d|&", s) or firm(a or b): return None
    na, nb = norm(a), norm(b)
    if not 2 <= len(nb) <= 5 or (na and nb[-1] not in na): return None   # both forms must carry the same surname
    return b.title() if b.isupper() or b.islower() else b
for ds in ("business-licences-2013-to-2024", "business-licences"):
    for r in csv.DictReader(curl_lines(API + ds + "/exports/csv?select=licencersn,businessname,businesstradename,status,issueddate,expireddate,businesstype,city,province&delimiter=%3B", "utf-8-sig"), delimiter=";"):
        st["yearly licences"] += 1; who = holder(r["businessname"]); nm = clean(r["businesstradename"]).strip(" ,.")
        if not who: st["held by a company, or no clear person"] += 1; continue
        if len(nm) < 3 or not set(norm(nm)) - set(norm(who)) - set(norm(r["businessname"])) - {"DR", "MR", "MS", "MRS"}: st["a person without a trade name"] += 1; continue
        a, z = iso(r["issueddate"]), iso(r["expireddate"]); k = (" ".join(norm(nm)), " ".join(sorted(norm(who)))); o = B.setdefault(k, {"n": nm, "w": who, "a": None, "z": None, "last": ("", ""), "act": None, "t": None, "p": None})
        o["a"] = min(filter(None, (o["a"], a)), default=None); y = z or a or ""
        if y >= o["last"][0]: o["last"] = (y, r["status"]); o["act"] = clean(re.sub(r"\*Historic\*", "", r["businesstype"] or "")) or o["act"]; o["t"] = clean(r["city"]).title() or o["t"]; o["p"] = clean(r["province"]).upper() or o["p"]
        if r["status"] == "Issued" and z: o["z"] = max(filter(None, (o["z"], z)))
W = writer("cavan-v1"); ev = lambda d: no({"src": "ca-vancouver-licences", "as_of": d, "seen": DAY, "url": PAGE})
for (w, p), o in B.items():
    if not o["z"]: st["never issued"] += 1; continue
    live = o["z"] >= DAY and not GONE.search(o["last"][1] or ""); d = DAY if live else o["z"]; key = f"{w}|{p}"; b = company_bid("CA-VANCOUVER-LICENCE", key); x = person_bid(f"CA-VANCOUVER-LICENCE:{key}")
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True, "name": o["n"], "country": "CA", "region": o["p"] if o["p"] in ("BC", "AB", "ON", "QC") else "BC", "city": o["t"] or "Vancouver", "activity": o["act"], "first_seen": o["a"], "historic": None if live else True, "status": None if live else f"Last licence ended on {o['z']}", "ev": ev(d)})); W.put("entities", x, {"bid": x, "kind": "person", "name": o["w"], "method": "unresolved_local"}); st["businesses with their owner"] += 1; st["licence in force"] += live; st["last licence in the past eight years"] += o["z"] >= f"{int(DAY[:4]) - 8}"
    link(W, {"from": x, "to": b, "type": "controls", "role": "Holder of the business licence", "from_date": o["a"], "to_date": None if live else o["z"], "as_of": d, "status": "active" if live else "ended", "basis": "source_states", "conf": 0.8, "method": "unresolved_local", "ev": ev(d)})
if not TEST and st["businesses with their owner"] < 12_000: raise SystemExit("too few businesses read: nothing written")
W.close(dict(st))
