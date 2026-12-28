"""uainsol-v1: Ukraine, companies in bankruptcy, liquidation, rescue or preventive restructuring: every court notice, with the company's official number and the case number.
State Judicial Administration, open data, one whole file renewed every day: https://data.gov.ua/dataset/vidomosti-pro-spravi-pro-bankrutstvo-1 . Licence there: Creative Commons Attribution.
Companies only: numbers of up to eight digits. Private persons (ten digits) are left out, and so are notices of auctions and meetings, which repeat the case. One event per company, case and step.
"Opened" is a court case, not yet a bankruptcy: the headline says which. The war stops some courts, so a blank is not proof. Prints counts only.   Usage: build_uainsol.py [test]"""
import collections, csv, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
SET = "https://data.gov.ua/api/3/action/package_show?id=vidomosti-pro-spravi-pro-bankrutstvo-1"; PAGE = "https://data.gov.ua/dataset/vidomosti-pro-spravi-pro-bankrutstvo-1"; st = collections.Counter(); ev = {"src": "ua-court-insolvency", "seen": DAY, "url": PAGE}
u = next((r["url"] for r in json.loads(curl(SET))["result"]["resources"] if r["url"].endswith(".csv")), None)
if not u: raise SystemExit("the file is no longer there: nothing written")
SAY = [("визнання боржника банкрутом і відкриття ліквідаційної", "liquidation", "Declared bankrupt by the court, liquidation opened"), ("введення процедури санації", "rescue", "Court rescue procedure (sanation) opened"), ("затвердження плану санації до відкриття", "rescue", "Rescue plan put to the court before any bankruptcy case"),
       ("затвердження плану превентивної", "restructuring", "Preventive restructuring plan approved"), ("процедури превентивної реструктуризації", "restructuring", "Preventive restructuring opened"), ("відкриття провадження у справі про банкрутство", "bankruptcy_case", "Bankruptcy case opened by the court")]
R = csv.DictReader(curl_lines(u, "utf-8-sig"), delimiter="\t"); W = writer("uainsol-v1"); made, done = set(), set()
if not {"date", "type", "firm_edrpou", "firm_name", "case_number", "court_name"} <= set(R.fieldnames or []): raise SystemExit("the headings have changed: nothing written")
for r in R:
    st["notices"] += 1; i = clean(r["firm_edrpou"]); nm = clean(r["firm_name"]); t = clean(r["type"]); how = next((h for h in SAY if h[0] in t), None)
    if not how: st["auctions, meetings and personal cases: left out"] += 1; continue
    if not re.fullmatch(r"\d{5,8}", i): st["private persons, or no company number: left out"] += 1; continue
    if len(nm) < 3: continue
    i = i.zfill(8); m = re.fullmatch(r"(\d\d)\.(\d\d)\.(\d{4})", clean(r["date"])); d = f"{m[3]}-{m[2]}-{m[1]}" if m else None; case = clean(r["case_number"]); k = (i, case, how[1])
    if k in done: st["the same step twice"] += 1; continue
    done.add(k); b = company_bid("UA-EDR", i); st[how[2]] += 1
    if i not in made: made.add(i); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "name_local": nm, "ids": [f"UA-EDR:{i}"], "country": "UA", "ev": ev}); W.put("ids", b, {"id": f"UA-EDR:{i}", "bid": b, "method": "official_id"})
    end = re.fullmatch(r"(\d\d)\.(\d\d)\.(\d{4})", clean(r.get("end_registration_date")))
    W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "insolvency", "kind_of_action": how[1], "subject": "insolvency", "headline": how[2], "authority": "Ukraine, " + (clean(r["court_name"]) or "commercial court"), "reference": case or None, "from_date": d, "to_date": f"{end[3]}-{end[2]}-{end[1]}" if end else None, "status": "recorded", "register": "bankruptcy notices", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev})); st["events"] += 1
if len(made) < 8000: raise SystemExit(f"only {len(made)} companies: nothing written")
st["companies"] = len(made); W.close(dict(st))
