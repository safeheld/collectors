"""Brazil into the graph from the Receita Federal CNPJ open data.
Legal entities come from Empresas (one per 8-digit CNPJ root); establishments only give each entity its head-office
status, address area and start date (branches are not counted as companies). Sole traders (natureza 2135, empresario
individual) and natural-person registrations (natureza 4xxx) are left out. Partners and administrators from Socios:
companies by CNPJ root, people by name plus the masked CPF the register publishes, foreign partners by country and name.
A company based abroad (natureza 2216) carries its home country, so that it can be joined to its own home register (resolve.py, pass 4).
"build_br.py <job> <jobs> one" writes the one-person businesses (natureza 2135) instead, as builds of their own (br-one-v1-*): business name, number, status, town, state and start date.
The register prints the owner's personal tax number inside many of these names: it is cut out before anything is kept. No street, postcode, telephone or e-mail is kept."""
import csv, io, os, re, sys, zipfile, sqlite3, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from br_countries import CODE
from resolve_keys import SUF
keys = [k for k, _ in store.ls("src/reg/")]
def latest(prefix):   # newest day holding this file family
    days = sorted({k.split("/")[2] for k in keys if f"/br/{prefix}" in k})
    return days[-1] if days else None
def files(prefix):
    d = latest(prefix); return sorted({k.rsplit(".part", 1)[0] for k in keys if k.startswith(f"src/reg/{d}/br/{prefix}")}) if d else []
def rows(name):
    data = b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(name + ".part")))
    z = zipfile.ZipFile(io.BytesIO(data)); del data
    for n in z.namelist():
        yield from csv.reader(io.TextIOWrapper(z.open(n), encoding="latin-1", newline=""), delimiter=";")
def table(prefix):
    out = {}
    for f in files(prefix):
        for r in rows(f):
            if len(r) >= 2: out[r[0].strip()] = r[1].strip()
    return out
NAT, QUAL, PAIS = table("Naturezas"), table("Qualificacoes"), table("Paises")
print("tables", len(NAT), len(QUAL), len(PAIS), flush=True)
db = sqlite3.connect("/tmp/br.db"); db.execute("pragma journal_mode=off"); db.execute("pragma synchronous=off")
db.execute("create table m (b text primary key, st text, uf text, mun text, cep text, ini text, fant text, pais text, cid text)")
SIT = {"01": "null", "02": "active", "03": "suspended", "04": "inactive", "08": "closed"}
n = 0
for f in files("Estabelecimentos"):
    batch = []
    for r in rows(f):
        if len(r) < 21 or r[3] != "1": continue   # head office only
        batch.append((r[0], SIT.get(r[5], r[5]), r[19], r[20], r[18], r[10], r[4], CODE.get(r[9].strip().zfill(3)) if r[9].strip() else None, r[8].strip() or None))
        if len(batch) >= 200000: db.executemany("insert or replace into m values (?,?,?,?,?,?,?,?,?)", batch); n += len(batch); batch = []
    db.executemany("insert or replace into m values (?,?,?,?,?,?,?,?,?)", batch); n += len(batch); db.commit()
    print("head offices", f.rsplit("/", 1)[-1], n, flush=True)
JOB, JOBS = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1); ONE = "one" in sys.argv
def bare(n):   # "12.345.678 JOSE DA SILVA" and "JOSE DA SILVA 12345678901": the business number in front and the personal tax number behind are taken off, and so is any other long number
    n = re.sub(r"^\s*\d{2}\.?\d{3}\.?\d{3}\s+", "", n); n = re.sub(r"[\s\-]*\d[\d.\-/*]{7,}\d*", " ", n); n = re.sub(r"[\s\-]*(CPF|CNPJ)\b.*$", "", n, flags=re.I); return re.sub(r"\s+", " ", n).strip(" -.,")
class Part:   # Brazil is too large for one runner's disk: each parallel job keeps the shards it owns, as its own build root
    def __init__(self): self.w = Writer((f"br-one-v1-{JOB}" if ONE else f"br-v1-{JOB}") if JOBS > 1 else "br-one-v1" if ONE else "br-v1", ["entities", "ids"] if ONE else ["entities", "ids", "links"])
    def put(self, kind, bid, rec):
        if shard(bid) % JOBS == JOB: self.w.put(kind, bid, rec)
    def close(self, meta): self.w.close(meta)
ABROAD = {"2216", "3212"}   # companies, and foundations or associations, based abroad that hold shares or property in Brazil: the register names their home country
CORP = SUF | set("HOLDING HOLDINGS GROUP BANK FUND TRUST PARTNERS PARTNERSHIP CAPITAL INVESTMENT INVESTMENTS INTERNATIONAL VENTURES FOUNDATION INTERNACIONAL PARTICIPACOES COMERCIO INDUSTRIA GLOBAL ENTERPRISES SOLUTIONS SERVICES TECHNOLOGIES INVERSIONES".split()) - {"DE", "A", "S", "CO", "THE", "SE", "AS", "AB"}
W = Part(); st = collections.Counter(); TOWN = table("Municipios") if ONE else {}; SEEN = latest("Empresas")
for f in files("Empresas"):
    for r in rows(f):
        if len(r) < 7: continue
        root, name, nat = r[0], r[1], r[2]
        if ONE:
            if nat != "2135": continue
            b = company_bid("BR-CNPJ", root)
            if shard(b) % JOBS != JOB: continue
            nm = bare(name)
            if len(re.sub(r"[^A-Za-z]", "", nm)) < 3 or re.search(r"\d{9,}", nm): st["no usable name"] += 1; continue
            m = db.execute("select st, uf, mun, ini, fant from m where b=?", (root,)).fetchone() or (None,) * 5; tr = bare(m[4] or "")
            W.put("entities", b, {k: v for k, v in {"bid": b, "kind": "company", "one_person": True, "name": nm, "ids": [f"BR-CNPJ:{root}"], "country": "BR", "legal_form": "One-person business", "status": m[0], "region": m[1], "city": (TOWN.get(m[2] or "") or "").title() or None,
                "founded": f"{m[3][:4]}-{m[3][4:6]}-{m[3][6:]}" if m[3] and len(m[3]) == 8 and m[3] > "18" else None, "trading_name": tr if len(tr) > 2 and not re.search(r"\d{9,}", tr) and tr.upper() != nm.upper() else None, "ev": {"src": "br-receita-cnpj", "seen": SEEN}}.items() if v is not None})
            W.put("ids", b, {"id": f"BR-CNPJ:{root}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["active"] += m[0] == "active"; continue
        if nat == "2135" or nat.startswith("4"): st["sole_traders_and_persons_skipped"] += 1; continue
        m = db.execute("select st, uf, mun, cep, ini, fant, pais, cid from m where b=?", (root,)).fetchone() or (None,) * 8
        b = company_bid("BR-CNPJ", root)
        W.put("entities", b, {"bid": b, "kind": "company", "name": name, "ids": [f"BR-CNPJ:{root}"], "country": (m[6] or "BR") if nat in ABROAD else "BR", "legal_form": NAT.get(nat, nat),
                              "status": m[0], "region": m[1], "postcode": m[3], "founded": f"{m[4][:4]}-{m[4][4:6]}-{m[4][6:]}" if m[4] and len(m[4]) == 8 else None,
                              "trading_name": m[5] or None, **({"registered_in": "BR", **({"city": m[7]} if m[7] else {})} if nat in ABROAD and m[6] else {}), "capital": r[4] or None, "ev": {"src": "br-receita-cnpj", "seen": latest("Empresas")}})
        W.put("ids", b, {"id": f"BR-CNPJ:{root}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["active"] += m[0] == "active"; st["based_abroad"] += nat in ABROAD; st["based_abroad_country_named"] += nat in ABROAD and bool(m[6])
    print("companies", f.rsplit("/", 1)[-1], dict(st), flush=True)
db.close(); os.remove("/tmp/br.db")
if ONE: W.close(dict(st)); print("done", dict(st)); sys.exit(0)
OWNER_WORDS = ("SÓCIO", "SOCIO", "ACIONISTA", "TITULAR", "COTISTA", "QUOTISTA", "FUNDADOR", "CONSORCIADO", "PROPRIET")
for f in files("Socios"):
    for r in rows(f):
        if len(r) < 9: continue
        root, kind, nm, doc, qcode, since, pais = r[0], r[1], r[2].strip(), r[3].strip(), r[4], r[5], r[6]
        if not nm: continue
        cb = company_bid("BR-CNPJ", root); q = QUAL.get(qcode, qcode)
        if kind == "1" and len(doc) in (8, 14):   # corporate partner: published with its 8-character CNPJ root (older files carry all 14)
            pb = company_bid("BR-CNPJ", doc[:8]); meth = "official_id"; st["corporate_partners"] += 1
        elif kind == "1": st["corporate_partner_without_number"] += 1; continue
        elif kind == "3":   # a partner from abroad without a Brazilian number: a company when its name says so, otherwise a person
            c = PAIS.get(pais, ""); iso = CODE.get(pais.strip().zfill(3)) if pais.strip() else None; meth = "name_only"
            if set(norm(nm)) & CORP:
                pb = company_bid("FOREIGN-NAME", f"{c or 'ZZ'}|{' '.join(norm(nm))}"); st["foreign_companies_by_name"] += 1
                W.put("entities", pb, {"bid": pb, "kind": "company", "name": nm, "country_name": c or None, **({"country": iso} if iso else {}), "method": meth, "identity": "unresolved"})
            else:
                pb = person_bid(f"BR-PERSON:{' '.join(norm(nm))}|{doc or c}"); st["foreign_people"] += 1
                W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "country": iso, "method": meth})
        else:
            pb = person_bid(f"BR-PERSON:{' '.join(norm(nm))}|{doc}"); meth = "name+masked_id"
            W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "country": "BR", "method": meth}); st["people"] += 1
        owner = any(w in q.upper() for w in OWNER_WORDS)
        l = {"from": pb, "to": cb, "type": "controls" if owner else "officer_of", "role": q, "from_date": f"{since[:4]}-{since[4:6]}-{since[6:]}" if len(since) == 8 else None,
             "status": "active", "basis": "source_states", "method": meth, "ev": {"src": "br-receita-cnpj", "seen": latest("Socios")}}
        W.put("links", pb, l); W.put("links", cb, l); st["owner_links" if owner else "officer_links"] += 1
    print("partners", f.rsplit("/", 1)[-1], dict(st), flush=True)
W.close(dict(st))
