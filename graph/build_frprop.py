"""frprop-v1: France, what each company owns in land and buildings: parcels and premises held by every company and body, with its SIREN number, once a year (state of 1 January).
Source: tax administration (DGFiP), "Fichiers des locaux et des parcelles des personnes morales", Licence Ouverte 2.0: https://www.data.gouv.fr/datasets/fichiers-des-locaux-et-des-parcelles-des-personnes-morales (the ministry's own host closes its file addresses to programs, robots.txt: /api/).
Read here from the unified copy of the same files on the State's open-data host, made by a named contributor and also under Licence Ouverte 2.0: https://www.data.gouv.fr/datasets/fichiers-des-locaux-et-des-parcelles-des-personnes-morales-version-unifiee : 21,414,343 parcel lines and 22,840,518 premises lines.
Kept per company: number of parcels and premises owned (full owner, bare owner, usufruct, long lease counted apart), area, the towns with most, departments. Not kept: addresses of single premises, the State, towns, joint ownership of flats. Needs duckdb, as build_places.py does. Prints counts only.
Usage: build_frprop.py [test] [department number, for a trial]"""
import collections, json, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
import duckdb
SLUG = "fichiers-des-locaux-et-des-parcelles-des-personnes-morales-version-unifiee"; PAGE = "https://www.data.gouv.fr/datasets/fichiers-des-locaux-et-des-parcelles-des-personnes-morales"; st = collections.Counter(); DEP = next((a for a in ARGS if re.fullmatch(r"\d[\dAB]\d?", a)), "90" if TEST else None)
d = json.loads(curl(f"https://www.data.gouv.fr/api/1/datasets/{SLUG}/"))
if d.get("license") != "lov2": raise SystemExit("the licence shown is no longer Licence Ouverte 2.0: nothing written")
F = {k: next(r["url"] for r in d["resources"] if r["title"].startswith(k + "_personnes_morales")) for k in ("parcelles", "locaux")}
c = duckdb.connect(); c.execute("install httpfs; load httpfs"); c.execute(f"set memory_limit='{2 if TEST else 8}GB'; set temp_directory='/tmp/duck'")
OWN = {"Propriétaire": "own", "Nu-propriétaire": "bare", "Usufruitier": "use", "Emphytéote": "lease", "Preneur à construction": "lease"}; C = {}
for k, u in F.items():
    area = "sum(try_cast(contenance_subdivision_centiare as bigint))" if k == "parcelles" else "0"; key = "concat_ws('|', code_insee, prefixe, section, numero_parcelle" + (")" if k == "parcelles" else ", batiment, entree, niveau, porte)")   # an empty field must not make the whole key empty
    q = c.execute(f"""select numero_siren, any_value(denomination), any_value(forme_juridique_libelle), code_droit_libelle, departement, nom_commune, count(distinct {key}), {area}, max(millesime) from read_parquet('{u}')
        where numero_siren similar to '[0-9]{{9}}' and (groupe_personne_libelle like 'personnes morales%') {f"and departement = '{DEP}'" if DEP else ""} group by 1, 4, 5, 6""")
    while True:
        R = q.fetchmany(20000)
        if not R: break
        for s, nm, form, right, dep, town, n, a, y in R:
            r = OWN.get(right)
            if not r: st["managers, landlords by lease and others: left out"] += n; continue
            o = C.setdefault(s, {"n": clean(nm), "f": clean(form), "t": collections.Counter(), "d": set(), "y": 0, "a": 0}); o[(k, r)] = o.get((k, r), 0) + n; o["d"].add(dep); o["y"] = max(o["y"], int(y or 0))
            if r == "own": o["t"][clean(town).title()] += n; o["a"] += a or 0; st[f"{k} owned"] += n
    print(k, len(C), dict(st), flush=True)
W = writer("frprop-v1"); ev = {"src": "fr-dgfip-property", "seen": DAY, "url": PAGE}
for s, o in C.items():
    b = company_bid("FR-SIREN", s); st["companies"] += 1; g = lambda k, r: o.get((k, r)) or None
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "ids": [f"FR-SIREN:{s}"], "country": "FR", "ev": ev})); W.put("ids", b, {"id": f"FR-SIREN:{s}", "bid": b, "method": "official_id"})
    W.put("links", b, no({"from": b, "to": b, "type": "property", "role": "Owner of land and buildings in France", "parcels": g("parcelles", "own"), "premises": g("locaux", "own"), "hectares": round(o["a"] / 10000, 1) or None, "bare_ownership": (g("parcelles", "bare") or 0) + (g("locaux", "bare") or 0) or None, "usufruct": (g("parcelles", "use") or 0) + (g("locaux", "use") or 0) or None,
        "long_leases": (g("parcelles", "lease") or 0) + (g("locaux", "lease") or 0) or None, "towns": [f"{t} ({n})" for t, n in o["t"].most_common(5)], "town_count": len(o["t"]) or None, "departments": sorted(o["d"])[:12], "as_of": f"{o['y']}-01-01" if o["y"] else None, "status": "active", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}))
if not DEP and st["companies"] < 1_000_000: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
