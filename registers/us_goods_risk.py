"""Goods the US Department of Labor finds are made with child labour or forced labour, by country and customs code, with the goods made from them (public domain).
Output src/watchlists/goods_risk.json: {country: [[customs codes], good, forced, child, since, chain]}. Prints counts only."""
import csv, io, json, os, re, subprocess, sys, zipfile, collections
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities"))
def table(n):
    b = subprocess.run(["curl", "-sSfL", "-m", "120", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", f"https://data.dol.gov/data-catalog/ILAB/{n}/ILAB_{n}.zip"], capture_output=True, check=True).stdout; z = zipfile.ZipFile(io.BytesIO(b)); return [r for f in z.namelist() for r in csv.DictReader(io.TextIOWrapper(z.open(f), encoding="utf-8-sig"))]
NAME = {"Congo, Democratic Republic of the": "the Democratic Republic of the Congo", "Turkey (Türkiye)": "Türkiye", "Korea, North": "North Korea", "Philippines": "the Philippines", "Dominican Republic": "the Dominican Republic"}; low = lambda g: re.sub(r"\s*\(heterogenite\)", "", g.lower()).replace("aluminum", "aluminium")
H = collections.defaultdict(list)
for r in table("ImportWatch_Goods_HS"):
    c = re.sub(r"\D", "", r["hts_code"])[:6]
    if len(c) >= 4 and c not in H[r["good"]]: H[r["good"]].append(c)
core = table("ImportWatch_Core_Data"); by = {r["core_id"]: r for r in core}; G = collections.defaultdict(list); n = 0
for r in core:
    if not H.get(r["good"]): continue
    fl, cl, chain = bool(r["fl"]), bool(r["cl"]), ""
    if r["all_exploitations"] == "DER":
        root = [r]   # a finished good can have several inputs: follow each back to the goods where the abuse was found
        for _ in range(6): root = [by[i] for x in root for i in (re.split(r"\s*\|\|\s*", x["sc_parent_id"]) if x["all_exploitations"] == "DER" and x["sc_parent_id"] else [x["core_id"]]) if i in by]
        fl, cl = any(x["fl"] for x in root), any(x["cl"] for x in root); chain = (lambda L: L[0] if len(L) == 1 else ", ".join(L[:-1]) + " or " + L[-1])(list(dict.fromkeys(f"{low(x['good'])} from {NAME.get(x['country'], x['country'])}" for x in root)))
    y = re.match(r"\d{4}", r["der"] or r["fl"] or r["cl"] or ""); G[r["country_isocode"].strip()].append([H[r["good"]], r["good"], int(fl), int(cl), y[0] if y else None, chain]); n += 1
if len(core) < 400 or n < 0.9 * len(core): raise SystemExit("the list came back short: the last good copy stays")
s = json.dumps(G, ensure_ascii=False, separators=(",", ":")).encode(); print("countries", len(G), "goods", n, "bytes", len(s))
if os.environ.get("LOCAL"): open(os.environ["LOCAL"], "wb").write(s)
else: import store; store.put("src/watchlists/goods_risk.json", s)
