"""clprob-v1: companies in Chile that belong wholly or partly to a serving or former public official: ministers, members of parliament, judges, mayors, heads of service, directors of state bodies. Every one of them must declare the stakes they hold in companies
(Law 20.880); the Council for Transparency and the Comptroller General publish the declarations as open data, Creative Commons Attribution 4.0, renewed on Tuesdays and Fridays: https://www.infoprobidad.cl/DatosAbiertos/Catalogos
Files read: csvdeclaraciones (who, which body, which post, which day) and csvaccionDerecho (stakes, with the company's tax number). The newest declaration of each person stands; a stake named only in an older one is written as ended.
The file's quantity can be a number of shares or a percentage and does not say which, so it is kept as declared and never shown as a percentage. NOT read or kept: spouse and children, homes, cars, debts, values, marital status, profession, address.
Prints counts only.   Usage: build_clprob.py [declarations.csv stakes.csv] [test]"""
import collections, csv, io, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); BASE = "https://datos.cplt.cl/catalogos/infoprobidad/"; URL = "https://www.infoprobidad.cl/DatosAbiertos/Catalogos"
def rows(i, name, need):
    R = csv.DictReader(io.StringIO((open(ARGS[i], "rb").read() if ARGS else curl(BASE + name, 1200)).decode("utf-8-sig", "replace"), newline=""))
    if set(need) - set(R.fieldnames or []): raise SystemExit(f"{name}: columns have changed, nothing written: {R.fieldnames}")
    return R
def dv(n):   # the check digit of a Chilean tax number
    s = sum(int(d) * (2 + i % 6) for i, d in enumerate(reversed(n))); k = 11 - s % 11; return "0" if k == 11 else "K" if k == 10 else str(k)
P, WHO = {}, {}
for r in rows(0, "csvdeclaraciones", ("UriDeclaracion", "UriDeclarante", "Declaracion", "Institucion", "Cargo", "Tipo")):
    d, u = (r["Declaracion"] or "")[:10], r["UriDeclarante"]; WHO[r["UriDeclaracion"]] = (u, d); st["declarations"] += 1
    if d >= P.get(u, ("",))[0]: P[u] = (d, clean(r["Institucion"]), clean(r["Cargo"]), "CESE" in (r["Tipo"] or ""), clean(f"{r['Nombre']} {r['ApPaterno']} {r['ApMaterno']}"), r["UriDeclaracion"])
st["people who declared"] = len(P); S, NAME = {}, collections.defaultdict(collections.Counter)
for r in rows(1, "csvaccionDerecho", ("UriDeclaracion", "EntidadAccion", "RutJuridica", "Cantidad", "FechaAdquisicion", "Pais")):
    st["stakes declared"] += 1; n = re.sub(r"\D", "", r["RutJuridica"] or "").lstrip("0"); u, d = WHO.get(r["UriDeclaracion"], (None, None))
    if u and re.search(r"(?i)candidat", " ".join(str(x) for x in P[u][1:3])): st["stakes of candidates, left out"] += 1; continue   # a candidate holds no office
    if not u or not n or not 50_000_000 <= int(n) < 100_000_000: st["stakes without a Chilean company number, left out"] += 1; continue
    NAME[n][clean(r["EntidadAccion"])] += 1; k = (u, n)
    if k not in S or d >= S[k][0]: S[k] = (d, r["Cantidad"], iso(r["FechaAdquisicion"]), r["UriDeclaracion"])
if not TEST and (len(P) < 12000 or len(S) < 6000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W = writer("clprob-v1"); seen = set(); wide = collections.Counter(n for _, n in S)
for (u, n), (d, q, since, decl) in sorted(S.items()):
    i = f"{n}-{dv(n)}"; b = company_bid("CL-RUT", i); last, body, office, left, name, newest = P[u]; ev = {"src": "cl-infoprobidad", "seen": DAY, "as_of": d, "url": decl}; x = person_bid("CL-PROBIDAD:" + u.rsplit("/", 1)[-1]); on = decl == newest or d == last
    if b not in seen: seen.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": NAME[n].most_common(1)[0][0], "ids": [f"CL-RUT:{i}"], "country": "CL", "name_note": "as the official wrote it", "ev": ev}); W.put("ids", b, {"id": f"CL-RUT:{i}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["companies held by one or two officials"] += wide[n] < 3
    if x not in seen: seen.add(x); W.put("entities", x, no({"bid": x, "kind": "person", "name": name.title(), "country": "CL", "method": "official_id", "public_office": f"{office.capitalize()}, {body.title()}", "public_office_as_of": last, "public_office_left": left or None, "ev": ev})); st["officials with a stake"] += 1
    try: qty = f"{float(q):g}"
    except (TypeError, ValueError): qty = None
    st["stakes that stand" if on else "stakes only in an older declaration"] += 1
    link(W, {"from": x, "to": b, "type": "holds_shares", "role": "Partner or shareholder, as declared by a public official", "declared_quantity": qty, "from_date": since if since and since > "1920" else None, "as_of": d, "status": "active" if on else "ended", "basis": "source_states", "conf": .95, "method": "official_id", "ev": ev})
W.close(dict(st))
