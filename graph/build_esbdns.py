"""esbdns-v1: Spain, companies and associations that received public money: every grant published in the national grants database since 2022, summed per receiver and per public body that gave it.
General Comptroller of the State Administration (IGAE), Base de Datos Nacional de Subvenciones: https://www.infosubvenciones.es/bdnstrans/GE/es/inicio (open interface, no key).
Terms (https://www.infosubvenciones.es/bdnstrans/GE/es/avisolegal): "Las presentes condiciones generales permiten la reutilización de los documentos sometidos a ellas para fines comerciales y no comerciales". Name the source and its date.
THE TERMS FORBID THIS USE FOR PRIVATE PERSONS' DATA. So only receivers with an organisation's tax number are read: the site sorts names from A, masked private persons stand last ("***"), and reading of a period stops at the first of them. Co-owned property (letter E), which often carries people's names, and public bodies (P, Q, S) are left out.
The site keeps a grant to an organisation for four full years. A grant is a lawful payment, not a finding. Prints counts only.   Usage: build_esbdns.py [test] [first year] [last year]"""
import collections, datetime, json, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
API = "https://www.infosubvenciones.es/bdnstrans/api/concesiones/busqueda?vpd=GE&pageSize={}&page={}&order=beneficiario&direccion=asc&fechaDesde={}&fechaHasta={}"; SIZE = 10000; st = collections.Counter()
ev = {"src": "es-bdns", "seen": DAY, "url": "https://www.infosubvenciones.es/bdnstrans/GE/es/concesiones"}; Y = [int(a) for a in ARGS if re.fullmatch(r"20\d\d", a)]; Y0, Y1 = (Y + [2022])[0], (Y[1:] + [int(DAY[:4])])[0]
def nif(n):   # an organisation's number: a letter, seven digits, and a check mark that must be right
    if not re.fullmatch(r"[ABCDFGJNRUVW]\d{7}[0-9A-J]", n): return None
    s = sum(int(d) for d in n[2:8:2]) + sum(sum(divmod(int(d) * 2, 10)) for d in n[1:8:2]); c = (10 - s % 10) % 10; return n if n[8] in (str(c), "JABCDEFGHI"[c]) else None
def periods():
    if TEST and not Y: yield datetime.date(2023, 3, 1), datetime.date(2023, 3, 10); yield datetime.date(2026, 12, 1), datetime.date(2026, 12, 3); return
    d, end = datetime.date(Y0, 1, 1), min(datetime.date(Y1, 12, 31), datetime.date.fromisoformat(DAY))
    while d <= end: e = min(d + datetime.timedelta(9), end); yield d, e; d = e + datetime.timedelta(1)   # ten days at a time, so that no page lies deep
NAME, PAIR, seen = {}, {}, set()
for a, b in periods():
    p = 0
    while True:
        r = json.loads(curl(API.format(SIZE, p, a.strftime("%d/%m/%Y"), b.strftime("%d/%m/%Y")), 600)); time.sleep(2); st["calls"] += 1; rows = r.get("content") or []; done = not rows or r.get("last")
        if p == 0: st["grants of the periods, private persons included"] += r.get("totalElements") or 0
        for x in rows:
            who = clean(x.get("beneficiario")); i, _, nm = who.partition(" ")
            if who.startswith("*"): done = True; continue
            n = nif(i.upper()); nm = clean(nm).strip(" ,;\"'")
            if not n: st["not a company or association, or a number that is wrong: left out"] += 1; continue
            if x["id"] in seen or len(nm) < 3: continue
            seen.add(x["id"]); st["grants kept"] += 1; d = iso(x.get("fechaConcesion")); amt = float(x.get("importe") or 0); body = clean(x.get("nivel3") or x.get("nivel2")); k = (n, body, clean(x.get("nivel2")))
            if n not in NAME or d and d > (NAME[n][1] or ""): NAME[n] = (nm, d)
            o = PAIR.setdefault(k, [0.0, 0, d, d, ""]); o[0] += amt; o[1] += 1; o[2] = min(o[2] or d, d or o[2]); o[3] = max(o[3] or d, d or o[3]); o[4] = clean(x.get("convocatoria"))[:120] if d == o[3] else o[4]
        if done: break
        p += 1
    print(a, b, "receivers so far", len(NAME), flush=True)
if not TEST and len(NAME) < 150_000: raise SystemExit(f"only {len(NAME)} receivers: nothing written")
W = writer("esbdns-v1"); bodies = set()
for n, (nm, _) in NAME.items(): b = company_bid("ES-NIF", n); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "ids": [f"ES-NIF:{n}"], "country": "ES", "ev": ev}); W.put("ids", b, {"id": f"ES-NIF:{n}", "bid": b, "method": "official_id"})
for (n, body, above), v in PAIR.items():
    label = body if not above or norm(above) == norm(body) else f"{body} ({above})"; g = company_bid("GOV-BODY", "ES|" + " ".join(norm(label))); b = company_bid("ES-NIF", n)
    if g not in bodies: bodies.add(g); W.put("entities", g, {"bid": g, "kind": "government_body", "name": label, "country": "ES", "ev": ev})
    link(W, {"from": g, "to": b, "type": "funds", "class": "public_grant", "status": "granted", "value": round(v[0]) or None, "currency": "EUR", "awards": v[1], "from_date": v[2], "to_date": v[3], "purpose": v[4] or None, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}); st["body and receiver pairs"] += 1
st["receivers"] = len(NAME); st["public bodies"] = len(bodies); W.close(dict(st))
