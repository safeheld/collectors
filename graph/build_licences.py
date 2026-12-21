"""Regulated firms into the graph: every licence or registration in the Buckingham Licence Register (regulators' own
registers, refreshed weekly) becomes a 'holds_licence' link from the firm to its regulator, with licence type, reference,
status and source. The firm is joined to its permanent company ID by LEI, by French SIREN, or by a unique exact legal name
in the same country (shown as a Buckingham match); otherwise it stands as its own licensed-firm record."""
import csv, gzip, io, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
rows = list(csv.DictReader(io.StringIO(gzip.decompress(store.get("src/lic/snapshot.csv.gz")).decode())))
REPLACES = {"ca_fintrac_msb": "FINTRAC MSB Registry"}   # a fuller copy of a register replaces the main register's rows for it
for k, _ in store.ls("src/lic/extra/"):   # further registers collected by registers/regulatory.py
    if k.endswith(".csv.gz"):
        rep = REPLACES.get(k.split("/")[-1][:-7])
        if rep: rows = [r for r in rows if r.get("register") != rep]
        extra = list(csv.DictReader(io.StringIO(gzip.decompress(store.get(k)).decode()))); rows += extra; print("extra", k.split("/")[-1], len(extra), flush=True)
print("licences", len(rows), flush=True)
need = {x for x in (key((r.get("country") or "")[:2].upper(), r.get("name")) for r in rows) if x}
lei_bid, names, names_lei = {}, {}, {}
for b in ("uk-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1"):
    for kind in (("ids", "entities") if b in ("uk-v1", "fr-v1") else ("entities",)):
        for i in range(NS):
            try: t = gzip.decompress(store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz")).decode()
            except BaseException: continue
            for line in t.strip("\n").split("\n"):
                try: r = json.loads(line)
                except ValueError: continue
                if kind == "ids":
                    if r.get("id", "").startswith("LEI:"): lei_bid[r["id"][4:]] = r["bid"]
                elif r.get("kind") == "company" and r.get("ids") and r.get("identity") != "unresolved":
                    k = key((r.get("country") or "")[:2].upper(), r.get("name"))
                    if not (k and k in need): continue
                    d = names_lei if (r.get("ev") or {}).get("src") == "gleif" else names   # national register first, LEI record only as fallback
                    d[k] = None if (k in d and d[k] != r["bid"]) else r["bid"]
    print("index", b, "LEIs", len(lei_bid), "names", len(names), flush=True)
LEI = re.compile(r"\b([A-Z0-9]{18}[0-9]{2})\b")
W = Writer("licences-v1", ["entities", "ids", "links"]); st = collections.Counter(); regs = set()
for r in rows:
    c = (r.get("country") or "")[:2].upper(); ref = (r.get("reference") or "").strip()
    reg = company_bid("REGULATOR", r["register"])
    if reg not in regs:
        regs.add(reg); W.put("entities", reg, {"bid": reg, "kind": "regulator", "name": r["register"], "country": c or None, "ev": {"src": "buckingham-licence-register"}})
    m = LEI.search(ref.upper()); holder, method, conf = None, None, None
    if m and m.group(1) in lei_bid: holder, method, conf = lei_bid[m.group(1)], "lei", 1.0
    elif c == "FR" and re.fullmatch(r"\d{9}", ref): holder, method, conf = company_bid("FR-SIREN", ref), "siren", 1.0
    else:
        k = key(c, r.get("name")); t = (names.get(k) if k in names else names_lei.get(k)) if k else None
        if t: holder, method, conf = t, "country+exact_legal_name_unique", 0.8
    if holder: st["joined_" + method] += 1
    else:
        holder = company_bid("LICENSEE", r["key"]); method, conf = "register_record", 1.0; st["own_record"] += 1
        W.put("entities", holder, {"bid": holder, "kind": "company", "name": r.get("name"), "country": c or None, "identity": "unresolved",
                                   "address": r.get("address") or None, "ev": {"src": "buckingham-licence-register", "register": r["register"]}})
    l = {"from": holder, "to": reg, "type": "holds_licence", "licence_type": r.get("licence_type"), "reference": ref or None,
         "status": r.get("status"), "state": r.get("state") or None, "basis": "source_states", "conf": conf, "method": method,
         "identity_basis": "buckingham_infers" if conf < 1 else "official_id", "detail": json.loads(r["detail"]) if r.get("detail") else None,
         "ev": {"src": "buckingham-licence-register", "register": r["register"], "url": r.get("source_url"), "seen": time.strftime("%Y-%m-%d")}}
    W.put("links", holder, l); W.put("links", reg, l)
W.close({"licences": len(rows), "regulators": len(regs), **dict(st)})
