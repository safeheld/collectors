"""Australia into the graph: every organisation in the ABN bulk extract (ABN, ASIC company number, name, type, status,
state, postcode). Individuals (sole traders) are left out: companies only.
"build_au.py one" writes the sole traders instead, as a build of their own (au-one-v1): name, business number, status, state and start date, as the public register shows them. No postcode is kept."""
import io, os, sys, zipfile, collections
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys if k.count("/") > 3 and k.split("/")[3] == "au"})[-1]
def blob(name): return b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(f"src/reg/{day}/{name}.part")))
ONE = "one" in sys.argv; W = Writer("au-one-v1", ["entities", "ids"]) if ONE else Writer("au-v1", ["entities", "ids", "links"]); st = collections.Counter()
def t(e, path):
    x = e.find(path); return x.text.strip() if x is not None and x.text else None
for zname in ("au/public_split_1_10.zip", "au/public_split_11_20.zip"):
    z = zipfile.ZipFile(io.BytesIO(blob(zname)))
    for f in z.namelist():
        if not f.lower().endswith(".xml"): continue
        for _, e in ET.iterparse(z.open(f), events=("end",)):
            if e.tag != "ABR": continue
            st["records"] += 1
            me = e.find("MainEntity")
            if ONE:
                le, a = e.find("LegalEntity"), e.find("ABN"); abn = (a.text or "").strip() if a is not None else ""
                if le is None or not abn: e.clear(); continue
                nm = " ".join(x.text.strip() for x in le.findall("IndividualName/GivenName") + le.findall("IndividualName/FamilyName") if x.text and x.text.strip())
                if len(nm) > 2:
                    b = company_bid("AU-ABN", abn); biz = [x.text.strip() for o in e.findall("OtherEntity") for x in o.findall("NonIndividualName/NonIndividualNameText") if x.text and x.text.strip()]; d = a.get("ABNStatusFromDate") or ""
                    W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "one_person": True, "name": nm, "ids": [f"AU-ABN:{abn}"], "country": "AU", "legal_form": "Sole trader", "status": "active" if a.get("status") == "ACT" else "cancelled", "founded": d if d > "1900" else None, "region": t(le, "BusinessAddress/AddressDetails/State"), "trading_name": biz[0] if biz else None, "ev": {"src": "au-abr", "seen": day}}.items() if v is not None})
                    W.put("ids", b, {"id": f"AU-ABN:{abn}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["active"] += a.get("status") == "ACT"
                e.clear(); continue
            if me is None: st["individuals_skipped"] += 1; e.clear(); continue
            abn_el = e.find("ABN"); abn = (abn_el.text or "").strip() if abn_el is not None else ""
            if not abn: e.clear(); continue
            b = company_bid("AU-ABN", abn); ids = [f"AU-ABN:{abn}"]
            acn = t(e, "ASICNumber")
            if acn and acn.isdigit() and int(acn) > 0: ids.append(f"AU-ACN:{acn.zfill(9)}")
            W.put("entities", b, {"bid": b, "kind": "company", "name": t(me, "NonIndividualName/NonIndividualNameText"), "ids": ids, "country": "AU",
                                  "legal_form": t(e, "EntityType/EntityTypeText"), "status": "active" if abn_el.get("status") == "ACT" else "cancelled",
                                  "founded": abn_el.get("ABNStatusFromDate"), "region": t(me, "BusinessAddress/AddressDetails/State"),
                                  "postcode": t(me, "BusinessAddress/AddressDetails/Postcode"), "ev": {"src": "au-abr", "seen": day}})
            for i in ids: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
            st["companies"] += 1; st["with_acn"] += len(ids) > 1; e.clear()
    print(zname, dict(st), flush=True)
W.close(dict(st))
