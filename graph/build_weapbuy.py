"""weapbuy-v1: who makes weapons and ammunition for the United States government, by the product the contract buys. Source: USAspending.gov (United States government work, public domain; open interface, no key). Every contract carries a product code; the codes for bombs, land mines, ammunition,
grenades, rockets, guided missiles, torpedoes, nuclear ordnance, guns, chemical weapons, fighting vehicles and warships are asked one group at a time, and every firm paid 1 million dollars or more since 1 October 2016 is kept, with the sum. The company at the top of its group is asked for firms above 10 million.
A company joins by its government number (UEI). The answer also carries a D&B number: it is never kept. It says what was bought, never that the firm makes the whole weapon. Prints counts only.   Usage: build_weapbuy.py [test]"""
import collections, json, os, re, sys, time, urllib.request
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *
A = "https://api.usaspending.gov/api/v2/"; FROM = "2016-10-01"; FLOOR = 1e6; st = collections.Counter()
KINDS = [("nuclear weapons", "1105 1110 1115 1120 1125 1127 1130 1135 1140 1145 1190 1195"), ("bombs", "1325"), ("land mines", "1345"), ("ammunition", "1305 1310 1315 1320"), ("grenades", "1330"), ("rockets", "1340"), ("warheads and rocket motors of guided missiles", "1336 1337 1338"), ("guided missiles", "1410 1420 1425 1427 1430 1440"),
         ("naval mines, depth charges and torpedoes", "1350 1351 1352 1353 1354 1355 1356 1360 1361"), ("chemical weapons and agents", "1040 1365"), ("military explosives and fuzes", "1375 1376 1377 1386 1390"), ("guns up to 30 mm", "1005 1010"), ("guns above 30 mm", "1015 1020 1025 1030 1035"), ("launchers for rockets, torpedoes and missiles", "1045 1055"), ("fire control of weapons", "1210 1220 1230 1240 1260 1265 1270 1280"), ("tanks and fighting vehicles", "2350 2355"), ("warships", "1905")]
def ask(path, body=None):
    for t in range(6):
        try: time.sleep(.2); return json.load(urllib.request.urlopen(urllib.request.Request(A + path, json.dumps(body).encode() if body else None, {"content-type": "application/json", "user-agent": UA}), timeout=180))
        except Exception as e: err = e; time.sleep(6 * (t + 1))
    raise SystemExit("no answer from USAspending, nothing written: " + str(err)[:100])
F = {}
for kind, codes in KINDS:
    for page in range(1, 200):
        d = ask("search/spending_by_category/recipient/", {"category": "recipient", "filters": {"psc_codes": codes.split(), "award_type_codes": ["A", "B", "C", "D"], "time_period": [{"start_date": FROM, "end_date": DAY}]}, "limit": 100, "page": page}); R = d.get("results") or []
        for r in R:
            v, u = r.get("amount") or 0, str(r.get("uei") or "")
            if v < FLOOR: continue
            if not re.fullmatch(r"[A-Z0-9]{12}", u) or re.search(r"(?i)multiple|redacted|miscellaneous|undisclosed", r.get("name") or ""): st["no company number, or several firms in one line"] += 1; continue
            f = F.setdefault(u, {"n": clean(r["name"]), "id": r.get("recipient_id"), "k": {}}); f["k"][kind] = f["k"].get(kind, 0) + round(v)
        if not R or (R[-1].get("amount") or 0) < FLOOR or not (d.get("page_metadata") or {}).get("hasNext"): break
    st["firms: " + kind] = sum(kind in f["k"] for f in F.values())
big = sorted((u for u, f in F.items() if sum(f["k"].values()) >= 1e7 and f["id"]), key=lambda u: -sum(F[u]["k"].values())); PAR = {}
for u in big[:15] if TEST else big:   # who stands at the top, and in which country the firm sits
    p = ask("recipient/" + F[u]["id"] + "/"); F[u]["c"] = clean((p.get("location") or {}).get("country_code"))[:3]
    if re.fullmatch(r"[A-Z0-9]{12}", str(p.get("parent_uei") or "")) and p["parent_uei"] != u and p.get("parent_name"): F[u]["up"] = p["parent_uei"]; PAR[p["parent_uei"]] = clean(p["parent_name"]); st["with the company at the top"] += 1
W = writer("weapbuy-v1"); import pycountry
for u, n in PAR.items():
    if u not in F: b = company_bid("US-UEI", u); W.put("entities", b, {"bid": b, "kind": "company", "name": n, "ids": [f"US-UEI:{u}"], "ev": {"src": "us-usaspending", "seen": DAY, "url": "https://www.usaspending.gov/recipient"}}); st["companies at the top added"] += 1
for u, f in F.items():
    b = company_bid("US-UEI", u); url = f"https://www.usaspending.gov/recipient/{f['id']}/all" if f["id"] else "https://www.usaspending.gov/recipient"; ev = {"src": "us-usaspending", "url": url, "seen": DAY}; c = pycountry.countries.get(alpha_3=f.get("c") or ""); K = sorted(f["k"].items(), key=lambda x: -x[1])
    W.put("entities", b, no({"bid": b, "kind": "company", "name": f["n"], "ids": [f"US-UEI:{u}"], "country": c.alpha_2 if c else None, "ev": ev}))
    link(W, {"from": b, "to": b, "type": "event", "event": "weapons_supply", "from_date": FROM, "as_of": DAY, "status": "paid by the United States government", "weapon_kinds": [k for k, _ in K], "by_kind": [{"kind": k, "value": v} for k, v in K], "value": sum(f["k"].values()), "currency": "USD", "basis": "source_states", "conf": .97, "method": "official_id", "ev": ev}); st["firms"] += 1
    if f.get("up"): link(W, {"from": company_bid("US-UEI", f["up"]), "to": b, "type": "ultimate_parent_of", "status": "active", "basis": "source_states", "conf": .85, "method": "official_id", "ev": ev}); st["parent links"] += 1
if TEST and os.environ.get("SHOW"):
    import random; random.seed(3); [print("  ", F[u]["n"], "|", dict(sorted(F[u]["k"].items(), key=lambda x: -x[1])[:3])) for u in random.sample(sorted(F), 40)]
if not TEST and st["firms"] < 1000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
