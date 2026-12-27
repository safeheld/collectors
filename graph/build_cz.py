"""Czech Republic into the graph from the Ministry of Justice public register (current extracts).
Companies (ICO, name, legal form, seat), officers (statutory body, supervisory board, procura, liquidator), and owners
(s.r.o. members with share %, named shareholders of a.s.). People keyed by name + birth month; Czech companies by ICO;
foreign corporate owners by country + registration number."""
import gzip, io, os, sys, collections
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(__file__)); from core import *; import foreign as foreign_ids
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys if k.count("/") > 3 and k.split("/")[3] == "cz"})[-1]
files = sorted({k.rsplit(".part", 1)[0] for k in keys if k.startswith(f"src/reg/{day}/cz/")})
def blob(name): return b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(name + ".part")))
W = Writer("cz-v1", ["entities", "ids", "links"]); st = collections.Counter()
OFFICER = {"STATUTARNI_ORGAN": "board", "DOZORCI_RADA": "supervisory_board", "PROKURA": "procura", "LIKVIDATOR": "liquidator", "SPRAVNI_RADA": "board"}
OWNER = {"SPOLECNIK": "SPOLECNIK_OSOBA", "AKCIONAR_SEKCE": "AKCIONAR", "JEDINY_AKCIONAR": None}
cmap = {}; pending = []
def both(l):   # filed under the person or owner AND under the company, so the company page shows who runs and owns it
    for x in dict.fromkeys(shard(b) for b in (l["from"], l["to"])): W.put("links", l["from"] if shard(l["from"]) == x else l["to"], l)
def txt(e, p): x = e.findtext(p); return x.strip() if x else None
def party(o, adr, cb, role):
    """Return bid for the party described by an <osoba> element, writing its entity."""
    for s in o.iter("stat"):
        k, n = txt(s, "kod"), txt(s, "nazev")
        if k and n and len(k) == 2: cmap[n] = k.upper()
    ico = txt(o, "ico")
    if ico:
        b = company_bid("CZ-ICO", ico.zfill(8)); return b, "company"
    if txt(o, "nazev"):
        reg, cn = txt(o, "regCislo"), (txt(adr, "statNazev") if adr is not None else None)
        pending.append((o.findtext("nazev"), reg, cn, cb)); return None, "foreign"
    nm = " ".join(x for x in (txt(o, "jmeno"), txt(o, "prijmeni")) if x); dob = (txt(o, "narozDatum") or "")[:7]
    if not nm: return None, None
    stt = o.find("stat"); ctry = (txt(stt, "kod") or "").upper()[:2] if stt is not None else None
    if len(dob) == 7: pb, meth = person_bid(f"CZ-PERSON:{' '.join(norm(nm))}|{dob}"), "name+dob"
    else: pb, meth = person_bid(f"CZ-PERSON-LOCAL:{cb}|{' '.join(norm(nm))}"), "unresolved_local"
    W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "birth": dob or None, "nationality": ctry or None, "method": meth}); st["people"] += 1
    return pb, "person"
for f in files:
    for _, s in ET.iterparse(io.BytesIO(gzip.decompress(blob(f))), events=("end",)):
        if s.tag != "Subjekt": continue
        ico = (txt(s, "ico") or "").zfill(8)
        if ico.strip("0") == "": s.clear(); continue
        cb = company_bid("CZ-ICO", ico); form = seat = None
        for u in s.findall("udaje/Udaj"):
            k = txt(u, "udajTyp/kod")
            if k == "PRAVNI_FORMA": form = txt(u, "pravniForma/nazev")
            if k == "SIDLO": seat = u.find("adresa")
            if k in OFFICER:
                for p in u.findall("podudaje/Udaj"):
                    o = p.find("osoba")
                    if o is None or p.find("vymazDatum") is not None: continue
                    pb, kind = party(o, p.find("adresa"), cb, "officer")
                    if pb: both({"from": pb, "to": cb, "type": "officer_of", "role": txt(p, "funkce") or OFFICER[k], "from_date": txt(p, "funkceOd") or txt(p, "zapisDatum"),
                                               "status": "active", "basis": "source_states", "ev": {"src": "cz-or", "seen": day}}); st["officer_links"] += 1
            if k in ("SPOLECNIK", "AKCIONAR_SEKCE"):
                for p in u.findall("podudaje/Udaj"):
                    o = p.find("osoba")
                    if o is None or p.find("vymazDatum") is not None: continue
                    pct = None
                    for q in p.findall("podudaje/Udaj"):
                        sh = q.find("hodnotaUdaje/souhrn")
                        if sh is not None and txt(sh, "typ") == "PROCENTA":
                            try: pct = (pct or 0) + float((txt(sh, "textValue") or "").replace(",", "."))
                            except ValueError: pass
                    pb, kind = party(o, p.find("adresa"), cb, "owner")
                    l = {"type": "controls", "share_pct": pct, "from_date": txt(p, "zapisDatum"), "status": "active", "basis": "source_states", "ev": {"src": "cz-or", "seen": day}}
                    if pb: both(dict(l, **{"from": pb, "to": cb})); st["owner_links"] += 1
                    elif kind == "foreign": pending[-1] = pending[-1] + (l,)
        W.put("entities", cb, {"bid": cb, "kind": "company", "name": txt(s, "nazev"), "ids": [f"CZ-ICO:{ico}"], "country": "CZ", "legal_form": form,
                               "founded": txt(s, "zapisDatum"), "status": "active", "city": txt(seat, "obec") if seat is not None else None,
                               "postcode": txt(seat, "psc") if seat is not None else None, "ev": {"src": "cz-or", "seen": day}})
        W.put("ids", cb, {"id": f"CZ-ICO:{ico}", "bid": cb, "method": "official_id"}); st["companies"] += 1; s.clear()
    print(f.rsplit("/", 1)[-1], dict(st), flush=True)
for item in pending:
    if len(item) < 5: continue
    nm, reg, cn, cb, l = item; c = cmap.get(cn or "")
    ob, meth = foreign_ids.bid(c, reg if c else None, nm)
    W.put("entities", ob, {"bid": ob, "kind": "company", "name": nm, "country": c, "reg_no": reg, "method": meth, "identity": "unresolved"})
    both(dict(l, **{"from": ob, "to": cb})); st["foreign_owner_links"] += 1; st["foreign_with_reg"] += meth == "country+reg_no"
W.close(dict(st))
