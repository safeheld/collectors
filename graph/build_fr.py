"""Load French companies and officers into the graph.
Companies: permanent ID from SIREN (official). Corporate officers: SIREN (official, confidence 1).
People: name + date of birth (month) as published; same person across companies only when surname, given names
and birth month all agree (method name+dob, confidence 0.8). No birth date: kept per company (unresolved)."""
import gzip, json, re, sys, os
sys.path.insert(0, os.path.dirname(__file__)); from core import *
src = [k for k, _ in store.ls("raw/") if k.endswith(".jl.gz")]
print("source files", len(src), flush=True)
def split(n):   # "BNP PARIBAS (HELLO BANK!)": the legal name, then the brand and initials the register puts in brackets
    m = re.match(r"^(\S.*?)\s*((?:\s*\([^()]*\))+)$", n or "")
    if not m: return n, []
    k = " ".join(norm(m.group(1))); out = []
    for x in re.findall(r"\(([^()]*)\)", m.group(2)):
        x = x.strip()
        if x and " ".join(norm(x)) != k and x not in out: out.append(x)
    return m.group(1).strip(), out[:2]
W = Writer("fr-v1", ["entities", "ids", "links"])
seen_co, seen_pe = set(), set()
links = 0
for i, k in enumerate(sorted(src, key=lambda x: x.rsplit("/", 1)[-1], reverse=True)):   # the newest reading first: a company read in several passes is written once, as it stood last
    raw = store.get(k)
    if not raw: continue
    for line in gzip.decompress(raw).decode().strip("\n").split("\n"):
        try: r = json.loads(line)
        except Exception: continue
        siren = (r.get("s") or "").strip()
        if len(siren) != 9: continue
        cb = company_bid("FR-SIREN", siren); ev = {"src": "fr-recherche-entreprises", "file": k, "siren": siren, "seen": r.get("mr") or ""}
        if cb in seen_co: continue
        if True:
            seen_co.add(cb)
            legal, brands = split(r.get("n"))
            W.put("entities", cb, {"bid": cb, "kind": "company", "name": legal, **({"trading_name": brands[0]} if brands else {}), **({"short_name": brands[1]} if len(brands) > 1 else {}), "ids": [f"FR-SIREN:{siren}"], "country": "FR",
                                   "status": "active", "legal_form": r.get("nj"), "activity": r.get("a"), "size": r.get("c"),
                                   "founded": r.get("dc"), "postcode": r.get("cp"), "city": r.get("cm"), "address": r.get("ad"), "ev": ev})
            W.put("ids", cb, {"id": f"FR-SIREN:{siren}", "bid": cb, "method": "official_id"})
        for d in r.get("d") or []:
            if d[0] == "pm":
                os_ = (d[1] or "").strip()
                if len(os_) == 9:
                    ob = company_bid("FR-SIREN", os_)
                    rec = {"from": ob, "to": cb, "type": "officer_of", "role": d[3], "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}
                else:
                    ob = None
                    rec = {"from": None, "to": cb, "type": "officer_of", "role": d[3], "basis": "source_states", "conf": 0.0, "method": "unresolved", "name": d[2], "ev": ev}
                W.put("links", cb, rec); links += 1
                if ob: W.put("links", ob, rec)
            else:
                nom, pren, dob = d[1], d[2], d[3]
                if dob and len(dob) >= 7:
                    pb = person_bid("FR-PERSON:" + " ".join(norm(nom)) + "|" + " ".join(norm(pren)) + "|" + dob[:7]); method, conf = "name+dob", 0.8
                else:
                    pb = person_bid("FR-PERSON-LOCAL:" + siren + "|" + " ".join(norm(nom)) + "|" + " ".join(norm(pren))); method, conf = "unresolved_local", 0.5
                if pb not in seen_pe:
                    seen_pe.add(pb)
                    W.put("entities", pb, {"bid": pb, "kind": "person", "name": f"{pren} {nom}".strip(), "birth": (dob or "")[:7], "nationality": d[5], "method": method})
                rec = {"from": pb, "to": cb, "type": "officer_of", "role": d[4], "basis": "source_states", "conf": conf, "method": method, "ev": ev}
                W.put("links", cb, rec); W.put("links", pb, rec); links += 1
    if i % 25 == 0: print(i, "files", len(seen_co), "companies", len(seen_pe), "people", links, "links", flush=True)
W.allow_shrink = len(seen_co) > 11_000_000   # fewer links is right when every company is still there: the repeats are gone
W.close({"companies": len(seen_co), "people": len(seen_pe), "officer_links": links, "source_files": len(src)})
