"""Mexico into the graph from INEGI's DENUE (national statistical business directory), state by state. A legal entity is created
for each distinct business name (razon social) that carries a Mexican legal form (SA de CV, S de RL, SAPI, SC, AC, SOFOM and so on);
each of its establishments (keyed by INEGI's permanent CLEE code) is linked to it with branch_parent_of. Sole traders and
establishments without a registered business name are skipped. Prints headers and counts only."""
import csv, io, os, re, sys, zipfile, urllib.request, collections, tempfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8)
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
FORM = re.compile(r"\b(S ?A ?B?( DE C ?V)?|SAPI|S DE R ?L|SRL|S ?C ?(DE R ?L|DE C ?V)?|A ?C|I ?A ?P|SOFOM|SOFIPO|SPR( DE R ?L)?|SCL|SCP|SAS|SNC|ABP|S EN C)\b")
def clean(s): return re.sub(r"\s+", " ", re.sub(r"[.,;:\"']", " ", (s or "").upper())).strip()
W = Writer("mx-v1", ["entities", "ids", "links"]); st = collections.Counter(); day = time.strftime("%Y-%m-%d"); seen = set()
for ent in [*(f"{i:02d}" for i in range(1, 15)), "15_1", "15_2", *(f"{i:02d}" for i in range(16, 33))]:   # the State of Mexico comes in two files
    u = f"https://www.inegi.org.mx/contenidos/masiva/denue/denue_{ent}_csv.zip"
    tf = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=1800) as r:
                while True:
                    c = r.read(1 << 22)
                    if not c: break
                    tf.write(c)
            break
        except Exception as e: print(ent, "retry", type(e).__name__, flush=True); tf.seek(0); tf.truncate()
    tf.close()
    try: z = zipfile.ZipFile(tf.name)
    except Exception as e: raise SystemExit(f"{ent} is not a zip file: nothing written")
    for f in [i for i in z.namelist() if i.lower().endswith(".csv") and "conjunto_de_datos" in i.lower()]:
        rd = csv.reader(io.TextIOWrapper(z.open(f), encoding="latin-1")); h = [x.upper() for x in next(rd)]
        if ent == "01": print("header", h, flush=True)
        ix = {k: i for i, k in enumerate(h)}; g = lambda r, k: (r[ix[k]].strip() if k in ix and ix[k] < len(r) else "") or None
        for r in rd:
            st["establishments_read"] += 1
            rs = clean(g(r, "RAZ_SOCIAL"))
            if not rs or not FORM.search(rs): continue
            b = company_bid("MX-RS", rs)
            if b not in seen:
                seen.add(b)
                W.put("entities", b, {"bid": b, "kind": "company", "name": g(r, "RAZ_SOCIAL"), "ids": [f"MX-RS:{rs}"], "country": "MX", "status": "active",
                                      "region": g(r, "ENTIDAD"), "city": g(r, "MUNICIPIO"), "activity": g(r, "NOMBRE_ACT"), "activity_code": g(r, "CODIGO_ACT"),
                                      "ev": {"src": "mx-inegi-denue", "seen": day, "note": "legal entity identified by its registered business name in INEGI DENUE"}})
                W.put("ids", b, {"id": f"MX-RS:{rs}", "bid": b, "method": "registered_business_name"}); st["legal_entities"] += 1
            clee = g(r, "CLEE")
            if not clee: continue
            e = company_bid("MX-CLEE", clee)
            W.put("entities", e, {"bid": e, "kind": "establishment", "name": g(r, "NOM_ESTAB"), "ids": [f"MX-CLEE:{clee}"], "country": "MX", "status": "active",
                                  "region": g(r, "ENTIDAD"), "city": g(r, "MUNICIPIO"), "postcode": g(r, "COD_POSTAL"), "activity": g(r, "NOMBRE_ACT"),
                                  "employees": g(r, "PER_OCU"), "founded": g(r, "FECHA_ALTA"), "lat": g(r, "LATITUD"), "lon": g(r, "LONGITUD"),
                                  "ev": {"src": "mx-inegi-denue", "seen": day}})
            W.put("ids", e, {"id": f"MX-CLEE:{clee}", "bid": e, "method": "official_id"})
            W.put("links", b, {"type": "branch_parent_of", "from": b, "to": e, "method": "denue_razon_social", "conf": 0.95, "ev": {"src": "mx-inegi-denue", "seen": day}})
            st["establishments_linked"] += 1
    os.unlink(tf.name); print(ent, dict(st), flush=True)
W.close(dict(st))
