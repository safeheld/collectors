"""Colombia's national business register (RUES, Chambers of Commerce open data): every legal entity with its tax number, legal form,
status, formation, last renewal and legal representative. Natural-person traders are left out. Prints counts only."""
import collections, csv, io, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); PAGE = 100_000
COL = "razon_social,sigla,clase_identificacion,numero_identificacion,nit,organizacion_juridica,estado_matricula,fecha_matricula,fecha_cancelacion,ultimo_ano_renovado,cod_ciiu_act_econ_pri,camara_comercio,representante_legal"
def page(off):
    q = urllib.parse.urlencode({"$select": COL, "$where": "organizacion_juridica!='PERSONA NATURAL'", "$order": ":id", "$limit": PAGE, "$offset": off}, safe="$,:'!=")
    for t in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://www.datos.gov.co/resource/c82u-588k.csv?" + q.replace(" ", "%20").replace("+", "%20"), headers={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}), timeout=600) as r: return list(csv.DictReader(io.StringIO(r.read().decode("utf-8", "ignore"))))
        except Exception as e: print("retry", off, type(e).__name__, getattr(e, "code", ""), flush=True); time.sleep(15 * (t + 1))
    raise SystemExit("register not available")
def d8(x): return f"{x[:4]}-{x[4:6]}-{x[6:8]}" if re.match(r"(19|20)\d{6}$", x or "") else None
STAT = {"ACTIVA": "Active", "CANCELADA": "Cancelled", "MATRÍCULA CANCELADA LEY 1429": "Cancelled", "MATRÍCULA CANCELADA POR TRASLADO DE DOMICILIO": "Cancelled, moved to another chamber", "INACTIVA": "Inactive"}
best, st, off = {}, collections.Counter(), 0
while True:
    rows = page(off); off += PAGE
    for r in rows:
        st["read"] += 1; n = re.sub(r"\D", "", r["numero_identificacion"] if r["clase_identificacion"] == "NIT" else r["nit"] or "").lstrip("0")
        if len(n) == 10 and n[0] in "89": n = n[:9]   # with its check digit
        if not (len(n) == 9 and n[0] in "89") or not (r["razon_social"] or "").strip(): st["no_company_tax_number"] += 1; continue
        s = STAT.get(r["estado_matricula"], (r["estado_matricula"] or "").capitalize() or None); k = (s == "Active", r["ultimo_ano_renovado"] or "0", r["fecha_matricula"] or "")
        if n not in best or k > best[n][0]: best[n] = (k, s, r)
    print(off, len(best), flush=True)
    if len(rows) < PAGE: break
W = Writer("co-v1", ["entities", "ids", "links"])
import re
SIG = re.compile(r"[\s,.;:()-]+((Y|E|O|PERO|QUE|QUIEN|LA CUAL|TAMBIEN|ADEMAS)\s+)?(SE\s+)?(PUDIENDO|PODR[AÁ]N?|PODR\b|PUEDE)\b.*$|[\s,;:()-]+(CON\s+|Y\s+|O\s+|CUYA\s+|BAJO\s+)?(LAS?\s+)?SIGLAS?\b\s*(ES\b|SER[AÁ]\b)?[\s:.\"-]*.*$", re.I)
def named(x):   # "X S.A. PUDIENDO UTILIZAR LA SIGLA Y": the name is X S.A.
    x = " ".join(x.split()); y = SIG.sub("", x).strip(" ,;:-\"("); return y if len(y) >= 4 else x
for n, (_, s, r) in best.items():
    b = company_bid("CO-NIT", n)
    e = {"bid": b, "kind": "company", "name": named(r["razon_social"]), "name_local": " ".join(r["razon_social"].split()) if named(r["razon_social"]) != " ".join(r["razon_social"].split()) else None, "short_name": (r["sigla"] or "").strip() or None, "ids": ["CO-NIT:" + n], "country": "CO", "legal_form": (r["organizacion_juridica"] or "").capitalize() or None, "status": s, "founded": d8(r["fecha_matricula"]), "dissolved": d8(r["fecha_cancelacion"]),
         "last_renewed": r["ultimo_ano_renovado"] if (r["ultimo_ano_renovado"] or "0") > "1900" else None, "activity_code": r["cod_ciiu_act_econ_pri"] or None, "region": (r["camara_comercio"] or "").title() or None, "ev": {"src": "co-rues", "seen": DAY}}
    W.put("entities", b, {k: v for k, v in e.items() if v}); W.put("ids", b, {"id": "CO-NIT:" + n, "bid": b, "method": "official_id"}); st["companies"] += 1; st["active"] += s == "Active"
    p = " ".join((r["representante_legal"] or "").split())
    if len(p) > 6 and " " in p:
        x = person_bid(f"CO-PERSON-LOCAL:{n}|{' '.join(norm(p))}"); W.put("entities", x, {"bid": x, "kind": "person", "name": p.title(), "country": "CO", "method": "unresolved_local"})
        l = {"from": x, "to": b, "type": "officer_of", "role": "Legal representative", "status": "active" if s == "Active" else "ended", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": {"src": "co-rues", "seen": DAY}}
        W.put("links", b, l); W.put("links", x, l); st["representatives"] += 1
print("colombia", dict(st), flush=True); W.close(dict(st))
