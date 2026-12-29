"""dcowner-v1: the owners behind companies registered in Washington DC, from the District's own open file "Beneficial Owners" (opendata.dc.gov, Department of Licensing and Consumer Protection, CC BY 4.0). District law (section 29-102.01) has every company name each person who holds more than 10%, directly or through others, and
anyone below that who controls its decisions. The file does not say which of the two, nor the share: neither do we. Companies stand in reg2-v1 under the same register number. Non-profit bodies file the people who control them: marked so. Kept: name, day. Never kept: any address. Prints counts only.   Usage: build_dcowner.py [test]"""
import collections, json, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
B = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Business_Licensing_and_Grants_WebMercator/FeatureServer/2/query?"
st = collections.Counter(); W = writer("dcowner-v1"); seen, owned = set(), set(); last = 0
NOT = re.compile(r"\b(NONE|N A|NA|SAME|UNKNOWN|TBD|NOT APPLICABLE|SEE ATTACHED|VACANT|NO BENEFICIAL|SELF|TEST|PUBLICLY|SHAREHOLDERS?|MEMBERS?|VARIOUS)\b")
OWN = "Beneficial owner on the District of Columbia register (over 10%, or controls its decisions)"; NPO = "Person in control on the District of Columbia register (non-profit body)"
ev = {"src": "us-dc-dlcp", "seen": DAY, "url": "https://opendata.dc.gov/datasets/beneficial-owners"}
while True:
    F = json.loads(curl(B + urllib.parse.urlencode({"where": f"OBJECTID>{last}", "outFields": "OBJECTID,NAME,BUSINESSNAME,MODELTYPE,INITIALFILENUMBER,STATUS", "orderByFields": "OBJECTID", "resultRecordCount": 2000, "returnGeometry": "false", "f": "json"}), 200)).get("features") or []
    if not F: break
    for x in F:
        r = x["attributes"]; last = max(last, r["OBJECTID"]); st["lines"] += 1
        num, nm, co = clean(r["INITIALFILENUMBER"]), clean(re.sub(r"\([^)]*\)", " ", r["NAME"] or "")).strip(" ,.;:-'\""), clean(r["BUSINESSNAME"]); w = norm(nm)
        if not num or not co: st["no company"] += 1; continue
        if len(nm) < 4 or not w or len(nm) > 120 or NOT.search(" ".join(w).upper()) or re.search(r"@|\d{3}", nm): st["not a name"] += 1; continue
        if " ".join(w) == " ".join(norm(co)): st["names itself"] += 1; continue
        org = is_org(nm) or firm(nm); npo = bool(re.search("(?i)non-?profit", r["MODELTYPE"] or ""))
        if not org and (len(w) < 2 or len(w) > 6 or re.search(r"\d", nm)): st["not a full name"] += 1; continue
        if not org and nm.count(",") == 1 and not re.search(r"(?i),\s*(jr|sr|ii|iii|iv|esq|cpa|md|m\.d|phd|dds)\b\.?", nm): nm = person_name(nm)
        if nm.isupper() or nm.islower(): nm = nm if org else re.sub(r"\b(Ii|Iii|Iv)\b", lambda m: m[0].upper(), nm.title())
        k = (num, " ".join(sorted(norm(nm))))
        if k in seen: st["said twice"] += 1; continue
        seen.add(k); bid = company_bid("US-DC", num); live = bool(re.match(r"(?i)active|good", clean(r["STATUS"])))
        o = person_bid(f"US-DC-OWNER:{num}|{k[1]}"); W.put("entities", o, no({"bid": o, "kind": "company" if org else "person", "name": nm, "country": None if org else "US", "method": "unresolved_local"}))
        link(W, {"from": o, "to": bid, "type": "controls", "role": NPO if npo else OWN, "status": "active" if live else "recorded", "basis": "source_states", "conf": 0.95, "method": "unresolved_local", "ev": ev})
        st["OWNERS"] += 1; st["owner is a company" if org else "owner is a person"] += 1; st["of live companies"] += live; owned.add(num)
    if TEST and st["lines"] >= 20000: break
st["COMPANIES WITH AN OWNER"] = len(owned)
if not TEST and (st["lines"] < 400_000 or st["OWNERS"] < 250_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
