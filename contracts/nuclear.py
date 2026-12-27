"""Which companies the United States government pays for work on nuclear weapon systems, from its own published awards (USAspending.gov, public domain, open interface without a key).
Investors that exclude makers of nuclear weapons need the evidence: here it is the award itself. Awards are found by the name of the weapon system in the award's own description, then checked again word for word here; a company counts from 10 million dollars in all.
Writes src/serve/esg/nuclear.json: {as_of, firms: {id of our record: {name, systems, value, awards, first, last, largest: {what, value, url}}}}. The log carries counts only.   Usage: nuclear.py [test]"""
import collections, json, os, re, sys, time, urllib.parse, urllib.request
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")]
from core import store, company_bid
API = "https://api.usaspending.gov/api/v2/search/spending_by_award/"; TEST = "test" in sys.argv; DAY = time.strftime("%Y-%m-%d", time.gmtime())
SYS = [("Trident II missile", ["TRIDENT II", "TRIDENT D5"], r"TRIDENT\s*(II|2|\(?D-?5)|\bD5\s*(LE|MISSILE)"), ("Minuteman III missile", ["MINUTEMAN III", "MINUTEMAN 3"], r"MINUTEMAN\s*(III|3)|\bMM\s?III\b"),
       ("Sentinel missile", ["GROUND BASED STRATEGIC DETERRENT", "GBSD", "SENTINEL ICBM"], r"GROUND[ -]BASED STRATEGIC DETERRENT|\bGBSD\b|SENTINEL\b.{0,40}(ICBM|MISSILE|WEAPON)"), ("Long Range Stand Off nuclear cruise missile", ["LONG RANGE STAND OFF", "LONG RANGE STANDOFF", "LRSO"], r"LONG[ -]RANGE STAND[ -]?OFF|\bLRSO\b"),
       ("B61 nuclear bomb", ["B61-12", "B61-13", "B61 LIFE EXTENSION"], r"\bB-?61-?1[23]\b|B-?61 (LIFE EXTENSION|TAIL|NUCLEAR|BOMB)"), ("W80, W87, W88 and W93 nuclear warheads", ["W80-4", "W87-1", "W88 ALT", "W93"], r"\bW80-?4\b|\bW87-?1\b|\bW88\b.{0,30}(ALT|WARHEAD)|\bW93\b.{0,60}(WARHEAD|MK-?7|REENTRY|PROGRAM)"),
       ("Nuclear weapons complex", ["NUCLEAR WEAPONS", "NUCLEAR SECURITY ENTERPRISE", "NATIONAL SECURITY CAMPUS", "PANTEX", "Y-12 NATIONAL SECURITY COMPLEX", "SAVANNAH RIVER SITE", "NEVADA NATIONAL SECURITY SITE", "MISSION SUPPORT AND TEST SERVICES"], r"NUCLEAR WEAPONS? (COMPONENT|PRODUCTION|COMPLEX|PLANT|PROGRAM|STOCKPILE|SYSTEM)|MANAGEMENT AND OPERATION.{0,80}(PANTEX|Y-?12|KANSAS CITY|LIVERMORE|LOS ALAMOS|SANDIA)|(PANTEX|Y-?12|KANSAS CITY NATIONAL SECURITY CAMPUS|LIVERMORE|LOS ALAMOS|SANDIA).{0,80}MANAGEMENT AND OPERAT|MANAGEMENT AND OPERAT.{0,40}SAVANNAH RIVER SITE|MISSION SUPPORT AND TEST SERVICES.{0,40}FOR THE MANAGE"),
       ("Columbia class ballistic missile submarine", ["COLUMBIA CLASS", "OHIO REPLACEMENT"], r"COLUMBIA[ -]CLASS|OHIO[ -](CLASS )?REPLACEMENT")]
FIELDS = ["Award ID", "Recipient Name", "Recipient UEI", "Start Date", "End Date", "Award Amount", "Description", "generated_internal_id"]
def ask(body, url=API):
    for t in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode() if body else None, {"content-type": "application/json", "user-agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}), timeout=180))
        except Exception as e: err = e; time.sleep(6 * (t + 1))
    raise SystemExit("no answer from USAspending: " + str(err)[:100])
F, st, seen = {}, collections.Counter(), set()
for label, words, rx in SYS:
    for w in words:
        for page in range(1, 11):
            d = ask({"filters": {"keywords": [w], "award_type_codes": ["A", "B", "C", "D"], "time_period": [{"start_date": "2018-10-01", "end_date": DAY}]}, "fields": FIELDS, "page": page, "limit": 100, "sort": "Award Amount", "order": "desc"})
            R = d.get("results") or []; st["awards read"] += len(R)
            for r in R:
                text = " ".join(str(r.get("Description") or "").upper().split()); uei = str(r.get("Recipient UEI") or "").strip(); k = (label, r.get("generated_internal_id"))
                if not re.search(rx, text): st["name of the system not in the award's own words"] += 1; continue
                if not re.fullmatch(r"[A-Z0-9]{12}", uei): st["no company number"] += 1; continue
                if k in seen or not (r.get("Award Amount") or 0) > 0: continue
                seen.add(k); f = F.setdefault(uei, {"name": r["Recipient Name"], "ids": {}, "systems": collections.Counter(), "first": "9", "last": ""}); v = float(r["Award Amount"]); f["systems"][label] += v
                f["ids"][r["generated_internal_id"]] = v; f["first"] = min(f["first"], (r.get("Start Date") or "9")[:10]); f["last"] = max(f["last"], (r.get("End Date") or "")[:10])
                if v > (f.get("top") or (0,))[0]: f["top"] = (v, text[:180], r["generated_internal_id"])
            if len(R) < 100 or not (d.get("page_metadata") or {}).get("hasNext"): break
            time.sleep(.4)
    st["awards on " + label] = sum(1 for a, _ in seen if a == label)
OUT, UP = {}, {}
for uei, f in F.items():
    tot = sum(f["ids"].values())
    if tot < 1e7: st["under 10 million dollars"] += 1; continue
    OUT[company_bid("US-UEI", uei)] = {"name": f["name"], "systems": [s for s, _ in f["systems"].most_common()], "value": round(tot), "awards": len(f["ids"]), "first": f["first"], "last": f["last"] or None, "largest": {"what": f["top"][1], "value": round(f["top"][0]), "url": "https://www.usaspending.gov/award/" + f["top"][2]}}
    w = (ask(None, "https://api.usaspending.gov/api/v2/awards/" + urllib.parse.quote(f["top"][2], safe="") + "/") or {}).get("recipient") or {}; pu = str(w.get("parent_recipient_uei") or "").strip(); time.sleep(.3)
    if re.fullmatch(r"[A-Z0-9]{12}", pu) and pu != uei and w.get("parent_recipient_name"): UP.setdefault(pu, [w["parent_recipient_name"], []])[1].append((tot, OUT[company_bid("US-UEI", uei)], company_bid("US-UEI", uei)))
for pu, (nm, L) in UP.items():   # the company at the top answers for the contracts of the companies it owns
    b = company_bid("US-UEI", pu); o = OUT.setdefault(b, {"name": nm, "systems": [], "value": 0, "awards": 0, "first": min(x["first"] for _, x, _z in L), "last": max((x["last"] or "" for _, x, _z in L)) or None, "largest": max(L, key=lambda x: x[0])[1]["largest"]}); L.sort(key=lambda x: -x[0])
    o_ = [{"id": z, "name": x["name"], "systems": x["systems"], "value": v, "largest": x["largest"]} for v, x, z in L]; o["through"] = o_; st["companies at the top"] += 1
print(dict(st)); print("companies", len(OUT), "value in all", round(sum(x["value"] for x in OUT.values()) / 1e9, 1), "billion dollars", flush=True)
if len(OUT) < 15: raise SystemExit("too few companies: nothing written")
if not TEST: store.put("src/serve/esg/nuclear.json", json.dumps({"as_of": DAY, "source": "us-usaspending", "from": "2018-10-01", "firms": OUT}).encode()); print("written")
