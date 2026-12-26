"""wb-awards-v1: which companies win contracts paid for by World Bank loans, in which country and on which project. The World Bank publishes
every contract award in its investment projects (World Bank Group Finances, "Contract Awards in Investment Project Financing", since
fiscal year 2020, 303,706 rows on 26 December 2026; Creative Commons Attribution 4.0). Each row names the supplier, its country and the Bank's
own supplier number, the borrowing country, the project and the signed amount in US dollars.
The buyer is the borrowing government's project, not a named company, so the link runs from the supplier to that project as a public body.
A supplier is kept only when its name shows an organisation (individual consultants are left out). Prints counts only.
Run: python3 build_wbawards.py [largest number of rows to read]"""
import json, os, re, sys, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supply_shape import *
API = "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice?datasetId=DS00005&resourceId=RS00005&type=json"; PAGE = "https://financesone.worldbank.org/contract-awards-in-investment-project-financing/DS00005"
MAXROWS = int(ARGS[0]) if ARGS else None; STEP = 1000; MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
def day(x):
    m = re.fullmatch(r"(\d{1,2})-([A-Za-z]{3})-(\d{4})", x or ""); return f"{m.group(3)}-{MON[m.group(2).title()]:02d}-{int(m.group(1)):02d}" if m and m.group(2).title() in MON else None
S, PROJ, PAIR, st = {}, {}, {}, collections.Counter(); skip = 0; total = None
while total is None or skip < min(total, MAXROWS or total):
    for k in range(5):
        try: d = json.loads(fetch(f"{API}&top={STEP}&skip={skip}", t=120)); break
        except (ValueError, SystemExit): time.sleep(20 * (k + 1)); d = None
    if not d or "data" not in d: raise SystemExit(f"stopped at row {skip}: the service did not answer")
    total = d["count"]
    for r in d["data"]:
        st["rows"] += 1; nm = clean(r.get("supplier")); sid = clean(r.get("supplier_id")); cc = clean(r.get("supplier_country_code")).upper(); pid = clean(r.get("project_id")); bc = clean(r.get("borrower_country_code")).upper()
        if not nm or not pid: st["no_supplier_or_project"] += 1; continue
        if not is_org(nm): st["supplier_may_be_a_person_left_out"] += 1; continue
        k = ("WB", sid) if re.fullmatch(r"\d+", sid) else ("N", cc + "|" + " ".join(norm(nm))); S.setdefault(k, (nm, cc)); PROJ.setdefault(pid, (clean(r.get("project_name")), bc, clean(r.get("borrower_country"))))
        dd = day(r.get("contract_signing_date")); add(PAIR, (k, pid, clean(r.get("procurement_category"))), num(r.get("supplier_contract_amount_usd")), 1, dd, dd)
    skip += STEP; time.sleep(1.5)
    if skip % 20000 == 0: print("rows", st["rows"], "pairs", len(PAIR), flush=True)
if not TEST and len(PAIR) < 40_000: raise SystemExit(f"only {len(PAIR)} pairs: nothing written")
W = writer("wb-awards-v1"); ev = {"src": "world-bank-contract-awards", "url": PAGE, "seen": DAY}; done = set()
for (k, pid, cat), v in PAIR.items():
    nm, cc = S[k]; b = company_bid("WB-SUPPLIER", k[1]) if k[0] == "WB" else company_bid("FOREIGN-NAME", k[1]); pn, bc, bname = PROJ[pid]; g = company_bid("GOV-BODY", f"{bc}|WORLD BANK PROJECT {pid}")
    if b not in done:
        done.add(b); W.put("entities", b, {kk: vv for kk, vv in {"bid": b, "kind": "company", "name": nm, "ids": [f"WB-SUPPLIER:{k[1]}"] if k[0] == "WB" else None, "country": cc if re.fullmatch(r"[A-Z]{2}", cc) else None, "identity": "unresolved", "ev": ev}.items() if vv}); st["suppliers"] += 1
        if k[0] == "WB": W.put("ids", b, {"id": f"WB-SUPPLIER:{k[1]}", "bid": b, "method": "official_id"})
    if g not in done: done.add(g); W.put("entities", g, {"bid": g, "kind": "government_body", "name": f"{pn} (World Bank project {pid}, {bname})", "country": bc or None, "ev": ev}); st["projects"] += 1
    W.put("links", b, {"from": b, "to": g, "type": "government_contract", "class": cat or None, "status": "awarded", "value": round(v[0]) or None, "currency": "USD", "awards": v[1], "from_date": v[2], "to_date": v[3], "funder": "World Bank",
                       "basis": "source_states", "conf": 1.0, "method": "official_id" if k[0] == "WB" else "name_as_published", "ev": ev}); st["supplier_project_links"] += 1
    st["supplier_abroad"] += bool(cc and bc and cc != bc)
W.close({"rows_at_source": total, **dict(st)}); print({"rows_at_source": total, **dict(st)})
