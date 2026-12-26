"""ussbs-v1: who owns and runs the small firms that sell to the United States government, from the Small Business Administration's public directory (search.certifications.sba.gov; US public domain, the directory lets anybody export its results,
the column "Current principals" included). One search per state, far inside the 150,000 results the directory gives to a search. Kept: firm, its federal number (UEI) and supplier code (CAGE), trading name, town, state, ZIP code, website, year it
was set up, line of business, government certifications, and its principals with their titles. Not kept: one-person firms, contact persons, telephone, e-mail, street. Prints counts only.   Usage: build_ussbs.py [test] [state codes]"""
import collections, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; from firmname import firm; import foreign, subprocess
st = collections.Counter(); PAGE = "https://search.certifications.sba.gov/"; UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.com"
page = subprocess.run(["curl", "-sSL", "--fail", "-m", "60", "-A", UA, PAGE], capture_output=True).stdout.decode(); js = re.search(r'src="(/static/js/main[^"]+)"', page)
if not js: raise SystemExit("the directory's page has changed: nothing written")
src = subprocess.run(["curl", "-sSL", "--fail", "-m", "120", "-A", UA, PAGE.rstrip("/") + js.group(1)], capture_output=True).stdout.decode(); i = src.find('"VT - Vermont"'); STATES = json.loads(src[src.rfind("[", 0, i):src.find("]", i) + 1]) if i > 0 else []
if len(STATES) < 50: raise SystemExit("the list of states was not found: nothing written")
Q = {"searchProfiles": {"searchTerm": ""}, "location": {"states": [], "zipCodes": [], "counties": [], "districts": [], "msas": []}, "sbaCertifications": {"activeCerts": [], "isPreviousCert": False, "operatorType": "Or"}, "naics": {"codes": [], "isPrimary": False, "operatorType": "Or"},
     "selfCertifications": {"certifications": [], "operatorType": "Or"}, "keywords": {"list": [], "operatorType": "Or"}, "lastUpdated": {"date": {"label": "Anytime", "value": "anytime"}}, "samStatus": {"isActiveSAM": False}, "qualityAssuranceStandards": {"qas": []},
     "bondingLevels": {"constructionIndividual": "", "constructionAggregate": "", "serviceIndividual": "", "serviceAggregate": ""}, "businessSize": {"relationOperator": "at-least", "numberOfEmployees": ""}, "annualRevenue": {"relationOperator": "at-least", "annualGrossRevenue": ""}, "entityDetailId": ""}
def ask(state):
    Q["location"]["states"] = [{"value": state, "label": state}]
    for t in range(4):
        r = subprocess.run(["curl", "-sS", "--fail", "--compressed", "-m", "900", "-A", UA, "-H", "Content-Type: application/json", "-d", json.dumps(Q), PAGE + "_api/v2/search"], capture_output=True)
        try: return json.loads(r.stdout)["results"]
        except (ValueError, KeyError, TypeError): print("not read", state, r.returncode, r.stderr.decode()[:120], flush=True); time.sleep(20 * (t + 1))
    raise SystemExit(f"{state} was not answered: stopped, nothing written")
FORM = {"2L": "Corporation", "2K": "Partnership or limited liability company", "8H": "Non-profit corporation"}; CERT = {"active_8a_boolean": "8(a) disadvantaged business", "active_wosb_boolean": "woman-owned", "active_edwosb_boolean": "economically disadvantaged woman-owned", "active_vosb_boolean": "veteran-owned", "active_sdvosb_boolean": "service-disabled veteran-owned", "active_hz_boolean": "HUBZone", "hubzone_boolean": "HUBZone"}
OWNS = re.compile(r"\b(owner|member|partner|shareholder|stockholder|proprietor|founder|principal owner)\b", re.I); F = {}
def people(s):   # "JANE DOE - President; JOHN ROE - Vice President", the title sometimes missing
    for x in re.split(r"[;\n]+", s or ""):
        who, _, title = clean(x).partition(" - "); who = re.sub(r"^(Mr|Mrs|Ms|Dr)\.? ", "", clean(who).strip(" ,.")); yield who, clean(title)[:60]
for n, s in enumerate([x for x in STATES if not ARGS or x[:2] in ARGS]):
    R = ask(s); st["firms listed"] += len(R)
    if len(R) >= 150_000: raise SystemExit(f"{s} is at the directory's own limit: nothing written")
    for r in R:
        u = clean(r.get("uei")).upper(); nm = clean(r.get("legal_business_name")).strip(' ,"')
        if r.get("legal_structure") == "2J": st["one-person firms left out"] += 1; continue
        if not re.fullmatch(r"[A-Z0-9]{12}", u) or len(nm) < 3: st["no federal number"] += 1; continue
        if not firm(nm) and not is_org(nm) and r.get("legal_structure") not in ("2L", "8H"): st["not plainly a firm"] += 1; continue
        F[u] = {"nm": nm, "dba": clean(r.get("dba_name")), "city": clean(r.get("city")).title(), "s": s[:2], "z": re.sub(r"\D", "", r.get("zipcode") or "")[:5], "web": clean(r.get("website")).lower(), "y": clean(r.get("year_established")), "naics": clean(r.get("naics_primary")), "cage": clean(r.get("cage_code")).upper(),
                "form": FORM.get(r.get("legal_structure")), "live": r.get("sam_extract_code") == "A", "cert": sorted({v for k, v in CERT.items() if r.get(k) is True}), "d": time.strftime("%Y-%m-%d", time.gmtime(int(r["last_update_date"]))) if str(r.get("last_update_date") or "").isdigit() else None, "p": list(people(r.get("current_principals")))}
    print(s, len(R), "kept so far", len(F), flush=True); time.sleep(3)
W = writer("ussbs-v1"); seen = set()
for u, f in F.items():
    b = company_bid("US-UEI", u); ev = no({"src": "us-sba-directory", "as_of": f["d"], "seen": DAY, "url": f"https://search.certifications.sba.gov/profile/{u}/{f['cage']}" if f["cage"] else PAGE})
    W.put("entities", b, no({"bid": b, "kind": "company", "name": f["nm"], "trading_name": f["dba"] if f["dba"] and norm(f["dba"]) != norm(f["nm"]) else None, "ids": [f"US-UEI:{u}"] + ([f"US-CAGE:{f['cage']}"] if re.fullmatch(r"[A-Z0-9]{5}", f["cage"]) else []), "country": "US", "region": f["s"], "city": f["city"], "postcode": f["z"] if len(f["z"]) == 5 else None,
        "website": f["web"] if re.search(r"\.\w{2,}", f["web"]) else None, "founded": f["y"] if re.fullmatch(r"(1[6-9]|20)\d\d", f["y"]) else None, "legal_form": f["form"], "activity": f"NAICS {f['naics']}" if re.match(r"\d{4,6}$", f["naics"]) else None, "certifications": f["cert"] or None, "ev": ev}))
    W.put("ids", b, {"id": f"US-UEI:{u}", "bid": b, "method": "official_id"}); st["companies"] += 1; got = False
    if re.fullmatch(r"[A-Z0-9]{5}", f["cage"]): W.put("ids", b, {"id": f"US-CAGE:{f['cage']}", "bid": b, "method": "official_id"})
    for who, title in f["p"][:12]:
        w = norm(who)
        if len(w) < 2 or re.search(r"\d|@", who) or len(w) > 7: continue
        own = bool(OWNS.search(title)); role = "Owner (share not stated)" if own and title.lower() == "owner" else f"{title} (owner, share not stated)" if own else title or "Principal of the firm"
        if is_org(who) or firm(who):
            if w == norm(f["nm"]): continue
            x = foreign.bid("US", None, who)[0]; m = "country+name"
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "company", "name": who, "country": "US", "identity": "unresolved", "ev": ev})
        else:
            x = person_bid(f"US-UEI-LOCAL:{u}|{' '.join(sorted(w))}"); m = "unresolved_local"
            if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": m})
        got = True; link(W, {"from": x, "to": b, "type": "controls" if own else "officer_of", "role": role[:1].upper() + role[1:], "as_of": f["d"], "status": "active", "basis": "source_states", "conf": 0.8, "method": m, "ev": ev}); st["owners named" if own else "officers named"] += 1
    st["companies with a principal named"] += got
if not TEST and (st["companies"] < 150_000 or st["companies with a principal named"] < 40_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
