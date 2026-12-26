"""uswild-v1: who shipped what to whom, from the import declarations of the United States Fish and Wildlife Service: 5.5 million shipments of shoes, bags, clothing, shell, feather, fish and other goods with animal material, 2000 to 2014. The rare official customs file that names BOTH the American importer and the foreign supplier.
Source: LEMIS declarations, released under the Freedom of Information Act and cleaned by EcoHealth Alliance: Eskew and others (2019), https://zenodo.org/records/3565869, Creative Commons Attribution 4.0 (commercial use and passing on allowed with the authors named).
It ends in 2014: every link is dated and marked as history. Firms only: a name without a sign of a firm is left out, as hunters and collectors also declare. A name is as typed on the form, so one firm can stand under several spellings.
Read as one stream of 974 MB, nothing kept on disk. Prints counts only.   Usage: build_uswild.py [test] [rows to read, for a trial] [file.csv]"""
from tradekit import *
REC = "https://zenodo.org/records/3565869"; N = next((int(a) for a in ARGS if a.isdigit()), None); F = next((a for a in ARGS if a.endswith(".csv")), None); st = collections.Counter(); by = collections.Counter()
CODES = {(r["field"], r["code"]): clean(r["value"]) for r in csv.DictReader(curl(REC + "/files/lemis_codes.csv?download=1", 90).decode("utf-8-sig", "replace").splitlines())}; time.sleep(10)   # the site asks for ten seconds between calls
BIZ = re.compile(r"\b(LTD|LTDA|LLC|INC|CORP|CO|COMPANY|SA|SRL|SPA|GMBH|KG|BV|NV|PTY|PTE|PVT|BHD|GROUP|TRADING|TRADE|TRADERS?|IMPORTS?|IMPORTERS?|EXPORTS?|EXPORTERS?|EXP|IMP|INTERNATIONAL|INTL|INDUSTR\w+|IND|DISTRIBUT\w+|FACTORY|MANUFACTUR\w+|MFG|MFRS?|TANNERY|LEATHER\w*|SHOES?|FOOTWEAR|BOOTS?|HANDBAGS?|BAGS?|FASHIONS?|GARMENTS?|APPAREL|KNIT\w*|TEXTILES?|SILK|FURS?|FURRIERS?|FEATHERS?|DOWN|JEWEL\w*|WATCH\w*|SHELLS?|"
                 r"CRAFTS?|HANDICRAFTS?|ARTS?|GIFTS?|SEAFOODS?|FISH|FISHERIES|FISHERY|AQUARIUMS?|AQUATICS?|TROPICAL|REPTILES?|PETS?|CORALS?|MARINE|FARMS?|FOODS?|PRODUCTS?|PRODUCTIONS?|SUPPLY|SUPPLIES|STORES?|SHOP|BOUTIQUE|ENTERPRISES?|HOLDINGS?|DESIGNS?|COLLECTIONS?|BRANDS?|SPORTS?|OUTDOORS?|TAXIDERM\w+|SAFARIS?|OUTFITTERS|LABORATOR\w+|LABS?|BIO\w+|RESEARCH|SCIENTIFIC|PHARMA\w*|UNIVERSI\w+|INSTITUTE|MUSEUM|ZOO|SERVICES|WHOLESALE\w*|LOGISTICS|FREIGHT|EXPRESS|MUSIC\w*|GUITARS?|INSTRUMENTS?|PIANOS?|FURNITURE|USA|AMERICA|CHINA|HONG KONG|HK|SHENZHEN|SHANGHAI|GUANGZHOU|DONGGUAN|ZHEJIANG)\b")
UP = {}
def party(c, nm):   # -> record number, or None for a private person or no name
    k = (c, nm)
    if k in UP: return UP[k]
    t = tidy(nm); w = " ".join(norm(t)); ok = usable(t) and not re.match(r"(NA|SELF|SAME|PERSONAL|UNKNOWN|PRIVATE|NONE|N A|INDIVIDUAL|VARIOUS|TO ORDER)\b", w) and (firm(t) or supply_shape.is_org(t) or bool(BIZ.search(w)))
    brand = not ok and usable(t) and "," not in t and (len(w.split()) == 1 and len(w) >= 4 or "&" in t and len(w.split()) < 7) and not re.match(r"(NA|SELF|SAME|PERSONAL|UNKNOWN|PRIVATE|NONE|INDIVIDUAL|VARIOUS)\b", w)
    UP[k] = place(None if c in ("XX", "ZZ") else c, t) if ok or brand else None
    if UP[k]: NAME.setdefault(UP[k], (t, c)); brand and MAYBE.add(UP[k])
    return UP[k]
NAME, L, MAYBE, SH = {}, {}, set(), collections.Counter()   # MAYBE: one word, or two names joined by "&" (Gucci, Smith & Hawken): kept only when it ships often
rows = csv.DictReader(open(F, encoding="utf-8", errors="replace", newline="") if F else curl_lines(REC + "/files/lemis_2000_2014_cleaned.csv?download=1", "utf-8", 7200))
for r in rows:
    st["shipment lines"] += 1
    if N and st["shipment lines"] > N: break
    c = r["country_imp_exp"] if re.fullmatch(r"[A-Z]{2}", r["country_imp_exp"] or "") else "XX"; a, b = party(c, r["foreign_co"] or ""), party("US", r["us_co"] or "")
    if not a or not b or a == b or r["import_export"] != "I": st["a side not named, or not a firm"] += 1; continue
    try: v = float(r["value"] or 0)
    except ValueError: v = 0
    v = v if 0 < v < 5e7 else 0; d = r["shipment_date"] if re.fullmatch(r"\d{4}-\d\d-\d\d", r["shipment_date"] or "") else None; g = r["description"]; q = L.get((a, b))
    if q is None: q = L[(a, b)] = [0, 0.0, d, d, 0, {}, r["country_origin"]]
    q[0] += 1; q[1] += v; q[4] += r["action"] == "R"; q[5][g] = q[5].get(g, 0) + 1
    if d: q[2] = min(q[2] or d, d); q[3] = max(q[3] or d, d)
UP.clear()
for (a, b), q in L.items(): SH[a] += q[0]; SH[b] += q[0]
low = {x for x in MAYBE if SH[x] < 20}; L = {k: q for k, q in L.items() if k[0] not in low and k[1] not in low}; st["names kept because they ship often"] = len(MAYBE) - len(low); SH.clear(); print("pairs", len(L), "firms", len(NAME), flush=True); W = writer("uswild-v1"); used = set(); url = REC; src = "us-fws-lemis"
for (a, b), q in L.items():
    for x in (a, b):
        if x in used: continue
        used.add(x); nm, c = NAME[x]; W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "country": None if c in ("XX", "ZZ") else c, "identity": "unresolved", "method": "name+country", "conf": 0.6, "ev": {"src": src, "seen": DAY, "as_of": "2014-12-31", "url": url}})); by[c] += x == a; st["foreign suppliers"] += x == a; st["American importers"] += x == b; st["Chinese suppliers"] += x == a and c == "CN"
    link(W, {"from": a, "to": b, "type": "shipped_to", "class": "shipment_evidence", "shipments": q[0], "value_usd": round(q[1]) or None, "refused_at_border": q[4] or None, "value_basis": "import declarations", "first_seen": q[2], "last_seen": q[3], "status": "ended", "products": [CODES.get(("description", g), g) for g, _ in sorted(q[5].items(), key=lambda x: -x[1])[:4]], "basis": "source_states", "conf": 0.8, "method": "name_as_published", "ev": {"src": src, "seen": DAY, "url": url}}); st["supplier to importer links"] += 1; st["Chinese supplier links"] += NAME[a][1] == "CN"; st["shipments kept"] += q[0]; st["shipments refused"] += q[4]; st["value, million USD"] += q[1] / 1e6
st = {k: round(v) for k, v in st.items()}; print("suppliers by country", by.most_common(14), flush=True)
if not TEST and (N or st["supplier to importer links"] < 200_000): raise SystemExit(f"a trial, or too few: {st}: nothing written")
W.close(st)
