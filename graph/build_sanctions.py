"""Sanctions lists into the graph, straight from the official publishers (OFAC SDN, UK OFSI, UN, EU).
Each listing becomes a node with its own permanent ID. Where a list states a registration number for a country we hold
(UK company number, French SIREN, Colombian NIT), the listing is linked to that company's permanent ID (official_id).
Everything else stays as the listing itself until a later match. Prints counts only."""
import csv, io, re, sys, os, json, urllib.request, xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import pycountry
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()
def iso(c):
    c = (c or "").strip()
    if not c: return None
    fix = {"UNITED KINGDOM": "GB", "RUSSIA": "RU", "IRAN": "IR", "SYRIA": "SY", "NORTH KOREA": "KP", "KOREA, NORTH": "KP", "VENEZUELA": "VE",
           "BOLIVIA": "BO", "TURKEY": "TR", "TÜRKIYE": "TR", "VIETNAM": "VN", "TAIWAN": "TW", "BURMA": "MM", "CZECH REPUBLIC": "CZ", "UAE": "AE"}
    if c.upper() in fix: return fix[c.upper()]
    try: return pycountry.countries.lookup(c).alpha_2
    except LookupError:
        try: return pycountry.countries.search_fuzzy(c)[0].alpha_2
        except Exception: return None
REG = re.compile(r"(Registration ID|Registration Number|Company Number|Tax ID No\.|Business Registration Number|Business Number|Registration No\.|SIREN|NIT #|Government Gazette Number)\s*:?\s*([A-Za-z0-9\-/]+)\s*\(([^)]+)\)", re.I)
rows = []
# OFAC SDN (CSV with remarks carrying identifiers)
try:
    sdn = get("https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV").decode("latin-1")
    for r in csv.reader(io.StringIO(sdn)):
        if len(r) < 12: continue
        uid, name, typ, prog, remarks = r[0], r[1], (r[2] or "").strip(), r[3], r[11]
        regs = [(iso(c), re.sub(r"[^A-Za-z0-9]", "", n)) for _, n, c in REG.findall(remarks or "")]
        rows.append({"list": "OFAC-SDN", "uid": uid, "name": name, "type": "individual" if typ.lower() == "individual" else "entity", "programs": prog, "regs": regs})
    print("OFAC", sum(1 for x in rows if x["list"] == "OFAC-SDN"), flush=True)
except Exception as e: print("OFAC error", type(e).__name__, flush=True)
# UK OFSI consolidated list
try:
    t = get("https://ofsistorage.blob.core.windows.net/publishlive/2022format/ConList.csv").decode("latin-1").splitlines()
    rd = csv.reader(t[1:]); hdr = next(rd); ix = {h.strip(): i for i, h in enumerate(hdr)}
    g = lambda r, k: (r[ix[k]].strip() if k in ix and ix[k] < len(r) else "")
    seen = {}
    for r in rd:
        gid = g(r, "Group ID");
        if not gid: continue
        nm = " ".join(x for x in [g(r, f"Name {i}") for i in (1, 2, 3, 4, 5)] + [g(r, "Name 6")] if x)
        rec = seen.setdefault(gid, {"list": "UK-OFSI", "uid": gid, "name": nm, "type": "individual" if g(r, "Group Type").lower() == "individual" else "entity", "programs": g(r, "Regime"), "regs": []})
        other = " ".join(g(r, k) for k in ("Other Information", "Business Registration Number", "Company Number") if k in ix)
        for _, n, c in REG.findall(other): rec["regs"].append((iso(c), re.sub(r"[^A-Za-z0-9]", "", n)))
        if "Business Registration Number" in ix and g(r, "Business Registration Number") and g(r, "Country"):
            rec["regs"].append((iso(g(r, "Country")), re.sub(r"[^A-Za-z0-9]", "", g(r, "Business Registration Number"))))
    rows += list(seen.values()); print("UK", len(seen), flush=True)
except Exception as e: print("UK error", type(e).__name__, flush=True)
# UN consolidated list
try:
    x = ET.fromstring(get("https://scsanctions.un.org/resources/xml/en/consolidated.xml")); n = 0
    for tag, typ in (("INDIVIDUAL", "individual"), ("ENTITY", "entity")):
        for e in x.iter(tag):
            f = lambda k: (e.findtext(k) or "").strip()
            rows.append({"list": "UN", "uid": f("REFERENCE_NUMBER") or f("DATAID"), "name": " ".join(v for v in (f("FIRST_NAME"), f("SECOND_NAME"), f("THIRD_NAME")) if v),
                         "type": typ, "programs": f("UN_LIST_TYPE"), "regs": []}); n += 1
    print("UN", n, flush=True)
except Exception as e: print("UN error", type(e).__name__, flush=True)
# EU consolidated financial sanctions list
try:
    t = get("https://webgate.ec.europa.eu/fsd/fsf/public/files/csvFullSentencesList_1_1/content?token=dG9rZW4tMjAxNw").decode("utf-8-sig")
    rd = csv.DictReader(io.StringIO(t), delimiter=";"); seen = {}
    for r in rd:
        uid = r.get("Entity_LogicalId") or r.get("Entity_EU_ReferenceNumber");
        if not uid: continue
        rec = seen.setdefault(uid, {"list": "EU", "uid": uid, "name": r.get("NameAlias_WholeName") or "", "type": "individual" if (r.get("Entity_SubjectType") or "").lower().startswith("p") else "entity", "programs": r.get("Entity_Regulation_Programme") or "", "regs": []})
        num, ctry = (r.get("Identification_Number") or "").strip(), r.get("Identification_CountryIso2Code") or iso(r.get("Identification_CountryDescription"))
        if num and ctry and "regist" in (r.get("Identification_TypeDescription") or "").lower(): rec["regs"].append((ctry, re.sub(r"[^A-Za-z0-9]", "", num)))
    rows += list(seen.values()); print("EU", len(seen), flush=True)
except Exception as e: print("EU error", type(e).__name__, flush=True)
SCHEME = {"GB": "GB-CH", "FR": "FR-SIREN", "CO": "CO-NIT"}
W = Writer("sanctions-v1", ["entities", "ids", "links"]); linked = 0
for r in rows:
    b = company_bid("SANCTION", f"{r['list']}:{r['uid']}")
    W.put("entities", b, {"bid": b, "kind": "sanction_listing", "name": r["name"], "subject_type": r["type"], "list": r["list"], "programs": r["programs"],
                          "ids": [f"SANCTION:{r['list']}:{r['uid']}"], "ev": {"src": f"sanctions-{r['list'].lower()}", "seen": time.strftime("%Y-%m-%d")}})
    for c, num in set(r["regs"]):
        if c in SCHEME and num:
            v = num.zfill(8) if c == "GB" and num.isdigit() else (num[:9] if c == "FR" else num.split("-")[0])
            cb = company_bid(SCHEME[c], v)
            rec = {"from": cb, "to": b, "type": "sanctioned_as", "list": r["list"], "basis": "source_states", "conf": 1.0, "method": "official_id",
                   "ev": {"src": f"sanctions-{r['list'].lower()}", "uid": r["uid"], "seen": time.strftime("%Y-%m-%d")}}
            W.put("links", cb, rec); W.put("links", b, rec); linked += 1
W.close({"listings": len(rows), "by_list": {l: sum(1 for x in rows if x["list"] == l) for l in {x["list"] for x in rows}}, "linked_to_registered_companies": linked})
