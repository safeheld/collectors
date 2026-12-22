"""Estonia and Norway into the graph.
EE: companies (registry code), board and registry-card people, shareholders with % and beneficial owners. People carry the
register's own hashed personal code, so the same person is one ID across every Estonian company (official_id).
NO: all entities (organisation number) and all roles (board, CEO, auditors, owners of sole proprietorships). People keyed by
name and birth month (name+dob). Company role-holders keyed by organisation number."""
import gzip, io, json, os, sys, zipfile, csv, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *; import foreign as foreign_ids
import ijson, pycountry
keys = [k for k, _ in store.ls("src/reg/")]; day = sorted({k.split("/")[2] for k in keys})[-1]
def blob(name):
    hold = sorted({k.split("/")[2] for k in keys if f"/{name}.part" in k})   # the newest day that holds this file: each country is collected on its own day
    if not hold: raise SystemExit("no file " + name)
    parts = sorted(k for k in keys if k.startswith(f"src/reg/{hold[-1]}/{name}.part"))
    return b"".join(store.get(p) for p in parts)
def iso(c):
    c = (c or "").strip().upper()
    if len(c) == 2: return c
    try: return pycountry.countries.lookup(c).alpha_2
    except LookupError: return None
which = sys.argv[1] if len(sys.argv) > 1 else "ee"
st = collections.Counter()
if which == "ee":
    W = Writer("ee-v1", ["entities", "ids", "links"])
    z = zipfile.ZipFile(io.BytesIO(blob("ee/lihtandmed.csv.zip"))); f = z.open(z.namelist()[0])
    for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"), delimiter=";"):
        code = (r.get("ariregistri_kood") or "").strip()
        if not code: continue
        b = company_bid("EE-REG", code); st["companies"] += 1
        W.put("entities", b, {"bid": b, "kind": "company", "name": r.get("nimi"), "ids": [f"EE-REG:{code}"], "country": "EE", "status": r.get("ettevotja_staatus_tekstina"),
                              "legal_form": r.get("ettevotja_oiguslik_vorm"), "founded": r.get("ettevotja_esmakande_kpv"), "address": r.get("ads_normaliseeritud_taisaadress") or r.get("ettevotja_aadress"),
                              "ev": {"src": "ee-ariregister", "seen": day}})
        W.put("ids", b, {"id": f"EE-REG:{code}", "bid": b, "method": "official_id"})
    def people(name, listkey, rel):
        z = zipfile.ZipFile(io.BytesIO(blob(name))); f = z.open(z.namelist()[0])
        for comp in ijson.items(f, "item"):
            cb = company_bid("EE-REG", str(comp.get("ariregistri_kood")))
            for p in comp.get(listkey) or []:
                ev = {"src": "ee-ariregister", "file": name, "seen": day, "record": p.get("kirje_id")}
                legal = (p.get("isiku_tyyp") or "").upper().startswith("J")   # J = legal person, F = natural person
                regc = p.get("isikukood_registrikood"); fc, fcc = p.get("valis_kood"), iso(p.get("valis_kood_riik"))
                nm = " ".join(x for x in (p.get("eesnimi"), p.get("nimi_arinimi") or p.get("nimi")) if x)
                if legal and regc: ob, meth, conf = company_bid("EE-REG", str(regc)), "official_id", 1.0
                elif legal and fc and fcc:
                    (ob, meth), conf = foreign_ids.bid(fcc, fc, nm), 0.9
                    W.put("entities", ob, {"bid": ob, "kind": "company", "name": nm, "country": fcc, "reg_no": str(fc), "identity": "unresolved", "method": meth, "ev": ev})
                elif not legal and p.get("isikukood_hash"):
                    ob, meth, conf = person_bid(f"EE-PID:{p['isikukood_hash']}"), "official_id", 1.0
                    W.put("entities", ob, {"bid": ob, "kind": "person", "name": nm, "country": iso(p.get("aadress_riik")) or "EE", "method": meth})
                else: st[rel + "_unresolved"] += 1; continue
                l = {"from": ob, "to": cb, "type": rel, "role": p.get("isiku_roll_tekstina") or p.get("kontrolli_teostamise_viis_tekstina"),
                     "share_pct": p.get("osaluse_protsent"), "from_date": p.get("algus_kpv"), "to_date": p.get("lopp_kpv"),
                     "status": "ended" if p.get("lopp_kpv") else "active", "basis": "source_states", "conf": conf, "method": meth, "ev": ev}
                W.put("links", ob, l); W.put("links", cb, l); st[rel] += 1
    people("ee/kaardile_kantud_isikud.json.zip", "kaardile_kantud_isikud", "officer_of")
    people("ee/osanikud.json.zip", "osanikud", "controls")
    people("ee/kasusaajad.json.zip", "kasusaajad", "beneficial_owner_of")
    W.close(dict(st))
else:
    W = Writer("no-v1", ["entities", "ids", "links"])
    for fn in ("no/enheter.json.gz", "no/underenheter.json.gz"):
        for e in ijson.items(gzip.GzipFile(fileobj=io.BytesIO(blob(fn))), "item"):
            org = str(e.get("organisasjonsnummer") or "")
            if not org: continue
            b = company_bid("NO-ORG", org); adr = e.get("forretningsadresse") or e.get("beliggenhetsadresse") or {}
            W.put("entities", b, {"bid": b, "kind": "company", "name": e.get("navn"), "ids": [f"NO-ORG:{org}"], "country": adr.get("landkode") or "NO",
                                  "legal_form": (e.get("organisasjonsform") or {}).get("kode"), "founded": e.get("stiftelsesdato") or e.get("registreringsdatoEnhetsregisteret"),
                                  "status": "bankrupt" if e.get("konkurs") else ("winding up" if e.get("underAvvikling") else "active"),
                                  "postcode": adr.get("postnummer"), "city": adr.get("poststed"), "ev": {"src": "no-brreg", "seen": day}})
            W.put("ids", b, {"id": f"NO-ORG:{org}", "bid": b, "method": "official_id"}); st["entities"] += 1
            parent = e.get("overordnetEnhet")
            if parent:
                pb = company_bid("NO-ORG", str(parent)); l = {"from": pb, "to": b, "type": "branch_parent_of", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "no-brreg", "seen": day}}
                W.put("links", pb, l); W.put("links", b, l)
    for item in ijson.items(gzip.GzipFile(fileobj=io.BytesIO(blob("no/roller.json.gz"))), "item"):
        org = str(item.get("organisasjonsnummer") or (item.get("enhet") or {}).get("organisasjonsnummer") or "")
        if not org: st["roles_no_org"] += 1; continue
        cb = company_bid("NO-ORG", org)
        for grp in item.get("rollegrupper") or []:
            for r in grp.get("roller") or []:
                code = (r.get("type") or {}).get("kode"); desc = (r.get("type") or {}).get("beskrivelse")
                ev = {"src": "no-brreg-roller", "seen": day}
                if r.get("person"):
                    p = r["person"]; n = p.get("navn") or {}; nm = " ".join(x for x in (n.get("fornavn"), n.get("mellomnavn"), n.get("etternavn")) if x)
                    dob = str(p.get("fodselsdato") or "")[:7]
                    if not (nm and len(dob) == 7): st["person_no_dob"] += 1; continue
                    ob = person_bid(f"NO-PERSON:{' '.join(norm(nm))}|{dob}"); meth, conf = "name+dob", 0.8
                    W.put("entities", ob, {"bid": ob, "kind": "person", "name": nm, "birth": dob, "country": "NO", "method": meth})
                elif r.get("enhet"):
                    ob = company_bid("NO-ORG", str(r["enhet"].get("organisasjonsnummer"))); meth, conf = "official_id", 1.0
                else: continue
                rel = "controls" if code in ("INNH", "DTPR", "DTSO", "KOMP") else "officer_of"
                l = {"from": ob, "to": cb, "type": rel, "role": desc or code, "role_code": code, "status": "ended" if r.get("fratraadt") else "active",
                     "basis": "source_states", "conf": conf, "method": meth, "ev": ev}
                W.put("links", ob, l); W.put("links", cb, l); st[rel] += 1
    W.close(dict(st))
