"""ghgreg-v1: greenhouse gas emissions by company, as companies must report them to their government, each joined by its official number.
Canada: Greenhouse Gas Reporting Program, every large plant with its reporting company and business number, 2004 to today (Environment and Climate Change Canada, Open Government Licence - Canada). Australia: National Greenhouse and Energy Reporting, controlling corporations above the threshold with business number (Clean Energy Regulator, CC BY 4.0).
France: greenhouse gas reports (BEGES), firms of 500 staff and more and those that report by choice, with SIREN (ADEME, Licence Ouverte 2.0). France also: the gender equality index of firms of 50 staff and more, with SIREN (Ministry of Labour, Licence Ouverte 2.0): the newest mark out of 100.
Names, telephone numbers and e-mails of contact persons and the D&B number stand in the Canadian file: never read. Prints counts only.   Usage: build_ghgreg.py [test] [ca.csv au.csv fr.csv egapro.xlsx]"""
import collections, csv, io, os, re, sys, tempfile
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign, openpyxl
st = collections.Counter(); F = [a for a in ARGS if os.path.isfile(a)]; W = writer("ghgreg-v1"); seen = {}
CA = "https://data-donnees.az.ec.gc.ca/api/file?path=/substances%2Fmonitor%2Fgreenhouse-gas-reporting-program-ghgrp-facility-greenhouse-gas-ghg-data%2FPDGES-GHGRP-GHGEmissionsGES-2004-Present.csv"; AU = "https://cer.gov.au/markets/reports-and-data/nger-reporting-data-and-registers/corporate-emissions-and-energy-data-{}-{}"; FR = "https://data.ademe.fr/data-fair/api/v1/datasets/9nd9avrbto3l14md-wkode4o/lines?size=5000&format=csv&select=siren_principal,raison_sociale,annee_de_reporting,date_de_publication,structure_obligee,type_de_structure,id," + ",".join(f"emissions_publication_p{a}{b}" for a, n in ((1, 5), (2, 2), (3, 5), (4, 5), (5, 4), (6, 1)) for b in range(1, n + 1)); EG = "https://egapro.travail.gouv.fr/index-egalite-fh.xlsx"
f = lambda x: float(str(x).replace(",", "").replace(" ", "")) if re.fullmatch(r"-?[\d, ]+(\.\d+)?", str(x if x is not None else "").strip()) else 0.0
def ent(b, nm, cc, ids, ev):
    if b not in seen: seen[b] = nm; W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": cc, "ids": ids, "identity": None if ids else "unresolved", "ev": ev}))
def ev_(b, event, **k): link(W, {"from": b, "to": b, "type": "event", "event": event, "status": "reported by the company to its government", "basis": "source_states", **k})
# Canada
t = (open(F[0], "rb").read() if F else curl(CA, 1200)).decode("utf-8-sig", "replace"); C = {}; H = None
for r in csv.DictReader(io.StringIO(t, newline="")):
    if H is None:
        c = lambda s: next((k for k in r if k.startswith(s)), None) or sys.exit("the Canadian file has changed: no " + s); H = [c(s) for s in ("Reference Year", "Facility Name", "Facility Province", "Reporting Company Legal Name", "Reporting Company Business Number", "Total Emissions", "English Facility NAICS Code Description", "Reporting Company Trade Name")]
    y, fac, prov, nm, bn, tot, ind, tn = (r[h] or "" for h in H); st["Canada plant years"] += 1; nm = clean(nm)
    if not nm or re.search(r"(?i)^(city|ville|municipality|regional municipality|town|metro vancouver|capital regional) ", nm): st["Canada public bodies or blank"] += 1; continue
    bn = re.sub(r"\D", "", bn)[:9]; k = bn if len(bn) == 9 and int(bn) else "N|" + " ".join(norm(nm)); o = C.setdefault(k, {"y": collections.defaultdict(lambda: [0.0, []]), "n": {}, "ind": collections.Counter(), "t": clean(tn)}); o["y"][y][0] += f(tot); o["y"][y][1].append((f(tot), clean(fac), clean(prov))); o["n"][y] = nm; o["ind"][clean(ind)] += 1
for k, o in C.items():
    y = max(o["y"]); nm = o["n"][y]; b = foreign.bid("CA", None, nm)[0] if k[:2] == "N|" else company_bid("CA-BN", k); ev = {"src": "ca-ghgrp", "url": "https://open.canada.ca/data/en/dataset/a8ba14b7-7f23-462a-bdbb-83b0ef629823", "seen": DAY}; y0 = str(int(y) - 5); ent(b, nm, "CA", None if k[:2] == "N|" else [f"CA-BN:{k}"], ev); st["Canada companies"] += 1
    ev_(b, "greenhouse_gas_emissions", from_date=f"{y}-01-01", year=int(y), tonnes_co2e=round(o["y"][y][0]), scope="direct, large plants in Canada", plants=len(o["y"][y][1]), five_years_before=round(o["y"][y0][0]) if y0 in o["y"] else None, industry=[x for x, _ in o["ind"].most_common(2)], largest=[{"site": n, "region": p, "tonnes": round(q)} for q, n, p in sorted(o["y"][y][1], reverse=True)[:3]], conf=.97 if k[:2] != "N|" else .9, method="official_id" if k[:2] != "N|" else "named_by_the_source", ev=ev)
# Australia
if F: au, yy = open(F[1], "rb").read(), "2024-25"
else:
    for y in range(int(DAY[:4]), int(DAY[:4]) - 4, -1):
        r = subprocess.run(["curl", "-sSL", "--fail", "-A", UA, "--max-time", "120", AU.format(y - 1, str(y)[2:])], capture_output=True); m = re.search(rb'href="(/document/greenhouse-and-energy-information-registered-corporation-[^"]+)"[^>]*>(?:(?!</a>).)*icon-csv', r.stdout, re.S)
        if r.returncode == 0 and m: au, yy = curl("https://cer.gov.au" + m[1].decode()), f"{y - 1}-{str(y)[2:]}"; break
    else: raise SystemExit("no Australian file: nothing written")
for r in csv.DictReader(io.StringIO(au.decode("utf-8-sig", "replace"), newline="")):
    k = list(r); nm, n = clean(r[k[0]]), re.sub(r"\D", "", r[k[1]] or ""); st["Australia rows"] += 1
    if not nm: continue
    b = company_bid("AU-ABN", n) if len(n) == 11 else foreign.bid("AU", None, nm)[0]; ev = {"src": "au-nger", "url": AU.format(yy[:4], yy[5:]), "seen": DAY}; ent(b, nm, "AU", [f"AU-ABN:{n}"] if len(n) == 11 else None, ev); st["Australia companies"] += 1; st["Australia with its number"] += len(n) == 11
    ev_(b, "greenhouse_gas_emissions", from_date=f"{yy[:4]}-07-01", year=int(yy[:4]) + 1, tonnes_co2e=round(f(r[k[2]])), tonnes_from_bought_energy=round(f(r[k[3]])), energy_gigajoules=round(f(r[k[4]])), scope="direct, the whole group in Australia", conf=.97 if len(n) == 11 else .9, method="official_id" if len(n) == 11 else "named_by_the_source", ev=ev)
# France: reports
if F: parts = [open(F[2], "rb").read()]
else:
    parts, u = [], FR
    while u:   # the interface gives the next page in a header
        with tempfile.NamedTemporaryFile() as h: b = subprocess.run(["curl", "-sSL", "--fail", "-A", UA, "-D", h.name, u], capture_output=True).stdout; hd = open(h.name).read()
        if not b: raise SystemExit("the French file broke off: nothing written")
        parts.append(b); m = re.search(r'(?im)^link:.*<([^>]+)>;\s*rel="?next', hd); u = m[1].replace("http://", "https://") if m else None
Z = {}
for b in parts:
    for r in csv.DictReader(io.StringIO(b.decode("utf-8-sig", "replace"), newline="")):
        s = re.sub(r"\D", "", r["SIREN principal"] or ""); st["France reports"] += 1
        if len(s) != 9 or r["Type de structure"] not in ("Entreprise", "Association", ""): st["France public bodies or no number"] += 1; continue
        k = (r["Année de reporting"], r["Date de publication"])
        if s not in Z or k > Z[s][0]: Z[s] = (k, r)
for s, (k, r) in Z.items():
    P = {n: sum(f(v) for c, v in r.items() if c and c.startswith(f"Emissions publication P{n}.")) for n in "123456"}; b = company_bid("FR-SIREN", s); ev = {"src": "fr-ademe-beges", "url": f"https://bilans-ges.ademe.fr/bilans/consultation/{r['Id']}", "seen": DAY}; ent(b, clean(r["Raison sociale"]), "FR", [f"FR-SIREN:{s}"], ev); tot = sum(P.values()); st["France companies with a report"] += 1; st["France: over 100 million tonnes, as filed, marked"] += tot > 1e8
    ev_(b, "greenhouse_gas_emissions", from_date=k[1] or None, year=int(k[0]) if k[0].isdigit() else None, tonnes_co2e=round(P["1"]), tonnes_from_bought_energy=round(P["2"]), tonnes_in_supply_chain_and_use=round(sum(P[x] for x in "3456")) or None, scope="as the company defines it", duty=r["Structure obligée"] in ("1", "true", "True") or None, implausible=True if tot > 1e8 else None, conf=.95, method="official_id", ev=ev)
# France: equality index
f_ = F[3] if F else os.path.join(tempfile.gettempdir(), "egapro.xlsx"); F or curl(EG, 600, f_); w = openpyxl.load_workbook(f_, read_only=True); I = {}; it = w.worksheets[0].iter_rows(values_only=True); h = list(next(it))
if h[:5] != ["Année", "Structure", "Tranche d'effectifs", "SIREN", "Raison Sociale"] or h[17] != "Note Index": raise SystemExit("the equality index has changed: " + str(h)[:200])
for r in it:
    s = re.sub(r"\D", "", str(r[3] or "")).zfill(9); st["index rows"] += 1
    if len(s) == 9 and (s not in I or int(r[0] or 0) >= I[s][0]): I[s] = (int(r[0] or 0), clean(r[4]), clean(r[2]), r[17], r[1] != "Entreprise")
for s, (y, nm, size, mark, group) in I.items():
    b = company_bid("FR-SIREN", s); ev = {"src": "fr-egapro", "url": "https://egapro.travail.gouv.fr/index-egalite-professionnelle/recherche?query=" + s, "seen": DAY}; ent(b, nm, "FR", [f"FR-SIREN:{s}"], ev); q = int(mark) if str(mark).isdigit() else None; st["France companies with an equality mark"] += q is not None; st["mark under 75, the legal floor"] += q is not None and q < 75
    ev_(b, "gender_equality_index", from_date=f"{y}-12-31", year=y, mark_of_100=q, below_legal_floor=True if q is not None and q < 75 else None, not_enough_data=True if q is None else None, staff=size or None, for_a_group_of_companies=group or None, conf=.97, method="official_id", ev=ev)
st["COMPANIES"] = len(seen)
if TEST and os.environ.get("SHOW"):
    import random; random.seed(1); [print("  ", x) for x in random.sample(sorted(seen.values()), 20)]; print(sorted(((round(max(o["y"][max(o["y"])][0], 0)), o["n"][max(o["y"])]) for o in C.values()), reverse=True)[:6])
if not TEST and len(seen) < 20000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
