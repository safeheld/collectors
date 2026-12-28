"""escontract-v1: Catalonia, who sells to the public sector: every contract published on the region's procurement platform, small ones included, summed per supplier (with its tax number) and public buyer.
Generalitat de Catalunya, open table ybgg-dgi6, renewed daily: https://analisi.transparenciacatalunya.cat/d/ybgg-dgi6
Licence, as for escat-v1, which we hold: Llicència oberta d'ús d'informació - Catalunya: reuse, distribution and derived works, "per a tot el món i sense cap limitació temporal", for "productes o serveis d'informació amb valor afegit"; name the source and its date.
A row can carry several lots, their winners set apart by "||". The same contract can stand in a row of its award and a row of its signing: it is counted once. Private persons' numbers are masked by the source and left out. Prints counts only.   Usage: build_escontract.py [test]"""
import collections, json, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
Q = "https://analisi.transparenciacatalunya.cat/resource/ybgg-dgi6.json?$select=identificacio_adjudicatari,denominacio_adjudicatari,import_adjudicacio_sense,data_adjudicacio_contracte,nom_organ,codi_organ,codi_expedient,numero_lot,resultat&$where=identificacio_adjudicatari%20is%20not%20null&$order=:id&$limit={}&$offset={}"
st = collections.Counter(); ev = {"src": "es-cat-contracts", "seen": DAY, "url": "https://analisi.transparenciacatalunya.cat/d/ybgg-dgi6"}; STEP = 20000 if TEST else 50000
def nif(n):   # an organisation's number: a letter, seven digits, and a check mark that must be right
    n = re.sub(r"[^0-9A-Z]", "", n.upper()); n = n[2:] if re.match(r"ES[A-W]\d{7}", n) else n
    if not re.fullmatch(r"[ABCDFGJNRUVW]\d{7}[0-9A-J]", n): return None
    s = sum(int(d) for d in n[2:8:2]) + sum(sum(divmod(int(d) * 2, 10)) for d in n[1:8:2]); c = (10 - s % 10) % 10; return n if n[8] in (str(c), "JABCDEFGHI"[c]) else None
def num(x):
    try: v = float(x); return v if 0 < v < 5e9 else 0.0
    except (TypeError, ValueError): return 0.0
NAME, PAIR, seen, off = {}, {}, set(), 0
while True:
    rows = json.loads(curl(Q.format(STEP, off), 600)); off += len(rows); time.sleep(1); st["rows"] += len(rows)
    for r in rows:
        I, N, V = (clean(r.get(k)).split("||") for k in ("identificacio_adjudicatari", "denominacio_adjudicatari", "import_adjudicacio_sense")); body = clean(r.get("nom_organ")); d = iso(clean(r.get("data_adjudicacio_contracte")).split("||")[0])
        if len(N) != len(I): st["winners and names do not pair up: left out"] += 1; continue
        for j, (i, nm) in enumerate(zip(I, N)):
            n = nif(i); nm = clean(nm).strip(" ,;\"'")
            if not n: st["a private person, a foreign firm or a wrong number: left out"] += 1; continue
            if len(nm) < 3 or not body: continue
            v = num(V[j]) if len(V) == len(I) else 0.0; k = (n, body, clean(r.get("codi_expedient")), clean(r.get("numero_lot")) or j, v)
            if k in seen: st["the same contract twice"] += 1; continue
            seen.add(k); st["contracts kept"] += 1
            if n not in NAME or (d or "") > (NAME[n][1] or ""): NAME[n] = (nm, d)
            o = PAIR.setdefault((n, body), [0.0, 0, d, d]); o[0] += v; o[1] += 1; o[2] = min(o[2] or d, d or o[2]) if o[2] or d else None; o[3] = max(o[3] or d, d or o[3]) if o[3] or d else None
    print("rows", off, "suppliers", len(NAME), flush=True)
    if len(rows) < STEP or TEST and off >= 60000: break
if not TEST and len(NAME) < 50_000: raise SystemExit(f"only {len(NAME)} suppliers: nothing written")
W = writer("escontract-v1"); bodies = set()
for n, (nm, _) in NAME.items(): b = company_bid("ES-NIF", n); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "ids": [f"ES-NIF:{n}"], "country": "ES", "ev": ev}); W.put("ids", b, {"id": f"ES-NIF:{n}", "bid": b, "method": "official_id"})
for (n, body), v in PAIR.items():
    g = company_bid("GOV-BODY", "ES|" + " ".join(norm(body)))
    if g not in bodies: bodies.add(g); W.put("entities", g, {"bid": g, "kind": "government_body", "name": body, "country": "ES", "region": "Catalonia", "ev": ev})
    link(W, {"from": company_bid("ES-NIF", n), "to": g, "type": "government_contract", "status": "awarded", "value": round(v[0]) or None, "currency": "EUR", "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}); st["supplier and buyer pairs"] += 1
st["suppliers"] = len(NAME); st["buyers"] = len(bodies); W.close(dict(st))
