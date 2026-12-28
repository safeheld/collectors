"""peoefa-v1: companies fined or ordered to repair by Peru's environmental regulator (Organismo de Evaluacion y Fiscalizacion Ambiental, OEFA), from its register of sanctioned environmental offenders (Registro Unico de Infractores Ambientales Sancionados):
mines, oil and gas, power stations, fish plants, factories, waste sites. Open Data Commons Attribution License, as the portal states: https://www.datosabiertos.gob.pe (commercial use allowed, source named). Each company joins by its tax number (RUC). One event per case; the breaches are counted, the first is quoted short.
Kept: company, sites, sector, region, case, resolution and its day, fine in Peruvian tax units (UIT), appeals. People without a company tax number are left out. Prints counts only.   Usage: build_peoefa.py [test] [file.csv]"""
import collections, csv, io, os, re, sys
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *
st = collections.Counter(); F = [a for a in ARGS if a.endswith(".csv")]; PAGE = "https://www.datosabiertos.gob.pe/dataset/registro-%C3%BAnico-de-infractores-ambientales-sancionados-organismo-de-evaluaci%C3%B3n-y"
if F: b = open(F[0], "rb").read()
else:
    u = re.findall(r'href="(https?://[^"]+Registro[^"]*Infractores[^"]*\.csv)"', curl(PAGE).decode("utf8", "replace")); b = curl(u[0], 900) if u else sys.exit("the file is not on the page: nothing written")
t = b.decode("utf-8-sig", "replace")
def mend(s):   # the file was written twice through the wrong alphabet: "MinerÃ­a"
    try: return s.encode("cp1252").decode("utf8") if "Ã" in s or "Â" in s else s
    except UnicodeError:
        s = re.sub(r"Ã.|Â.", lambda m: (lambda x: x if len(x) == 1 else m[0])(m[0].encode("latin1", "ignore").decode("utf8", "ignore") or m[0]), s); return s
v = lambda x: "" if clean(x) in ("-", "") else clean(mend(x)); d8 = lambda x: f"{x[:4]}-{x[4:6]}-{x[6:8]}" if re.fullmatch(r"20\d{6}", x or "") else None; num = lambda x: float(x.replace(",", ".")) if re.fullmatch(r"\d+([.,]\d+)?", x or "") else None
C = {}
for r in csv.DictReader(io.StringIO(t, newline=""), delimiter=";"):
    st["rows"] += 1; ruc = v(r["ID_DOC_ADMINISTRADO"])
    if not re.fullmatch(r"20\d{9}", ruc): st["no company tax number: a person, a sole trader or blank, left out"] += 1; continue
    nm = v(r["NOMBRE_ADMINISTRADO"])
    if re.search(r"(?i)\b(municipalidad|gobierno regional|ministerio|direcci[oó]n regional|universidad nacional)\b", nm): st["public bodies left out"] += 1; continue
    case = v(r["NRO_EXPEDIENTE"]) or v(r["NRO_RD"]); o = C.setdefault((ruc, case), {"n": nm, "s": set(), "sec": set(), "p": set(), "rd": set(), "d": [], "k": collections.Counter(), "what": [], "rows": 0, "fine": None, "app": set(), "rowfine": 0.0})
    o["rows"] += 1; [o[a].add(v(r[c])) for a, c in (("s", "NOMBRE_UNIDAD_FISCALIZABLE"), ("sec", "SUBSECTOR_ECONOMICO"), ("p", "DEPARTAMENTO"), ("rd", "NRO_RD"), ("app", "ACTO_RESUELVE")) if v(r[c])]; o["k"][v(r["TIPO_SANCION"])] += 1
    if d8(r["FECHA_RD"]): o["d"].append(d8(r["FECHA_RD"]))
    if v(r["DETALLE_INFRACCION"]): o["what"].append(v(r["DETALLE_INFRACCION"]))
    x = num(v(r["MULTA_EXPEDIENTE"])); o["fine"] = max(o["fine"] or 0, x) if x else o["fine"]; y = num(v(r["CANTIDAD_MULTA"])); o["rowfine"] += y or 0
W = writer("peoefa-v1"); names, secs = {}, collections.Counter()
for (ruc, case), o in C.items():
    b_ = company_bid("PE-RUC", ruc); ev = {"src": "pe-oefa-sanctions", "url": PAGE, "case": case, "seen": DAY}
    if b_ not in names: names[b_] = o["n"]; W.put("entities", b_, {"bid": b_, "kind": "company", "name": o["n"], "country": "PE", "ids": [f"PE-RUC:{ruc}"], "ev": ev}); W.put("ids", b_, {"id": f"PE-RUC:{ruc}", "bid": b_, "method": "official_id"})
    secs.update(o["sec"]); link(W, {"from": b_, "to": b_, "type": "event", "event": "environmental_penalty", "from_date": min(o["d"]) if o["d"] else None, "last_date": max(o["d"]) if o["d"] else None, "authority": "Organismo de Evaluacion y Fiscalizacion Ambiental, Peru", "case": case, "resolutions": sorted(o["rd"])[:4], "sites": sorted(o["s"])[:5] or None, "industry": sorted(o["sec"])[:3] or None, "region": sorted(o["p"])[:4] or None, "breaches": o["rows"], "measure": [k for k, _ in o["k"].most_common(3) if k] or None, "what": o["what"][0][:220] if o["what"] else None, "penalty": round(o["fine"] or o["rowfine"], 3) or None, "currency": "UIT" if o["fine"] or o["rowfine"] else None, "appeal": sorted(o["app"])[:3] or None, "basis": "source_states", "conf": .97, "method": "official_id", "ev": ev}); st["cases"] += 1; st["cases with a fine"] += bool(o["fine"] or o["rowfine"])
st["COMPANIES"] = len(names); print("sectors", secs.most_common(12))
if TEST and os.environ.get("SHOW"):
    import random; random.seed(1); [print("  ", x) for x in random.sample(sorted(names.values()), 40)]
if not TEST and len(names) < 1000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
