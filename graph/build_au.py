"""Australia into the graph: every organisation in the ABN bulk extract (ABN, ASIC company number, name, type, status,
state, postcode). Individuals (sole traders) are left out: companies only."""
import io, os, sys, zipfile, collections
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys if k.split("/")[3] == "au"})[-1]
def blob(name): return b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(f"src/reg/{day}/{name}.part")))
W = Writer("au-v1", ["entities", "ids", "links"]); st = collections.Counter()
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
