"""People who hold or held public office, and their close family, found among the directors and owners of companies. The list comes from
parliaments' open data and Wikidata (CC0). Local councillors are left out: the money laundering rules cover prominent national and
senior regional office. A person counts as the office holder on full name plus birth month; where a register gives no birth date, a
full name of three words or more in the office's own country is shown as a possible match only. Also writes the screening index."""
import collections, datetime, gzip, io, json, os, re, sys, tarfile, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
DAY = time.strftime("%Y-%m-%d"); T0 = datetime.date.today(); READ = store.stored("src/fin/layers/pep/done.json") or DAY   # the day the lists were read
BORN = {"uk-v1": "GB", "fr-v1": "FR", "cz-v1": "CZ", "lv-v1": "LV", "no-v1": "NO", "ro-v1": "RO", "ee-v1": "EE", "sk-v1": "SK", "fi-v1": "FI"}
PLAIN = {"es-v1": "ES", "co-v1": "CO", "ua-v1": "UA", "de-v1": "DE", "br-v1-0": "BR", "br-v1-1": "BR", "br-v1-2": "BR", "br-v1-3": "BR", "ch-v1": "CH", "cysi-v1": "CY", "us-v1": "US", "sec-owners-v1": "US", "ww-v1": None, "ecmd-v1": None, "do-v1": "DO", "mn-v1": "MN"}
TITLE = {"MR", "MRS", "MS", "MISS", "DR", "SIR", "LORD", "LADY", "DAME", "BARONESS", "PROF", "PROFESSOR", "RT", "HON", "MP", "MEP", "THE", "KC", "QC", "OBE", "CBE", "MBE", "BARON", "VISCOUNT", "EARL"}
LOCAL = re.compile(r"conseill?[eè]re?s? (communautaire|municipal)|community councill|parish council|^councillor|municipal|town council|city council|county council|borough council|district council|school board|alderman|mayor of(?! (london|paris|berlin|moscow|new york|madrid|rome|tokyo|beijing|shanghai|istanbul))|special guest|recorder$|circuit judge|assistant judge|deputy high court|magistrate|lay member|councilman|councilwoman|conseiller g[eé]n[eé]ral|conseiller d[eé]partemental|local councill|member of the .*(municipal|city|town|district|borough) ", re.I)
REGION = re.compile(r"state (senator|deputy|representative|legislat|assembly)|regional|provincial|landtag|county|prefect|governor|state house|house of delegates|cantonal|grand conseil|legislative assembly of|(parliament|assembly|cortes|corts|junta) (of|de) (the )?(bavaria|catalonia|andalus|andaluc|galicia|navarr|canar|extremadura|castil|arag|asturias|cantabria|murcia|la rioja|balearic|madrid|valenc)|basque parliament|diputado provincial|valencian corts|region|(alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|carolina|dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|tennessee|texas|utah|vermont|virginia|washington|wisconsin|wyoming) (house|senate|state|general|assembly)", re.I)
def pkey(n): w = sorted(x for x in norm(n) if x not in TITLE and len(x) > 1); return " ".join(w) if len(w) >= 2 else None
d10 = lambda x: x[:10] if re.match(r"\d{4}-\d\d", x or "") else None
PEP = {}; st = collections.Counter(); n = json.loads(store.get("src/fin/layers/pep/done.json"))["parts"]
for p in range(n):
    t = tarfile.open(fileobj=io.BytesIO(store.get(f"src/fin/layers/pep/p{p:03d}.tar")))
    for m in t:
        for rows in json.loads(gzip.decompress(t.extractfile(m).read())).values():
            for nm, pos, cc, a, z, born, src in rows:
                st["rows"] += 1; born = born[:7] if re.match(r"\d{4}", born or "") else ""; a, z = d10(a), d10(z); fam = "family member" in src
                if born and born < "1928" or z and z < "2006" or LOCAL.search(pos) and not fam or fam and LOCAL.search(pos.split("(", 1)[-1]): st["left_out"] += 1; continue
                if re.search(r"\bQ\d{4,}", pos): pos = re.sub(r" of Q\d+", " of an office holder", pos)
                k = pkey(nm)
                if not k: continue
                PEP.setdefault(k, []).append({"name": nm, "position": pos, "country": cc or None, "from": a, "to": z, "born": born or None, "tier": "family" if fam else "regional" if REGION.search(pos) else "national", "src": src.split(",")[0]})
for k, v in PEP.items():   # current office first, then the latest; each office once
    v.sort(key=lambda x: (x["tier"] == "family", x["to"] is not None, x["tier"] != "national", -int((x["to"] or x["from"] or "0001")[:4]))); seen = set()
    PEP[k] = [x for x in v if not ((x["position"], x["born"]) in seen or seen.add((x["position"], x["born"])))][:12]
st["names"] = len(PEP); print("office holders", dict(st), flush=True)
def lines(b, kind, i):
    d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); return gzip.decompress(d).decode().split("\n") if d else []
def recent(x, y=10): return not x["to"] or int(x["to"][:4]) >= T0.year - y
def find(t):   # people in the registers who carry an office holder's name
    b, i = t; out = []
    for line in lines(b, "entities", i):
        if '"kind":"person"' not in line: continue
        e = json.loads(line); k = pkey(e.get("name"))
        if k not in PEP: continue
        born = birth7(e.get("birth")) or str(e.get("birth") or "")[:4]
        if b in BORN and len(born) == 7:
            hit = [x for x in PEP[k] if x["born"] == born]
            if hit: out.append((e["bid"], b, e["name"], "name and birth month", hit))
        elif not born and b in PLAIN and len(k.split()) >= 3:
            c = PLAIN[b] or (e.get("country") or "")[:2]; hit = [x for x in PEP[k] if x["country"] == c and x["tier"] != "family" and (x["from"] or x["to"]) and recent(x)]   # without a birth date, only offices with known dates
            if hit and len({x["born"] for x in hit}) == 1: out.append((e["bid"], b, e["name"], "name and country only", hit))
    return out
P = {}
def roles(t):
    b, i = t; out = []
    for x in lines(b, "links", i):
        p = x.find('"from":"pe_')
        if p < 0 or x[p + 8:p + 27] not in P: continue
        l = json.loads(x)
        if l.get("type") in ("officer_of", "controls", "beneficial_owner_of") and shard(l["from"]) == i and l.get("status") not in ("ended", "historic") and str(l.get("to"))[:3] == "co_": out.append((l["from"], l["to"], l.get("role") or "Owner", (l.get("ev") or {}).get("src")))
    return out
def main():
    ctx = get_context("fork"); B = [*BORN, *PLAIN]; T = [(b, i) for b in B for i in range(NS)]; per = collections.Counter(); names = collections.Counter()
    with ctx.Pool(4) as pool:
        for o in pool.imap_unordered(find, T, chunksize=2):
            for bid, b, nm, how, hit in o: P[bid] = (nm, how, hit); names[(b, pkey(nm))] += 1; per[(b, how)] += 1
    crowd = {b for b, (nm, how, _) in P.items() if how != "name and birth month" and any(names[(x, pkey(nm))] > 25 for x in PLAIN)}
    for b in crowd: del P[b]
    st["common_names_left_out"] = len(crowd); print("people matched", len(P), {f"{a} {b}": v for (a, b), v in per.items()}, flush=True)
    W = Writer("pep-v1", ["links"]); L = collections.defaultdict(dict)
    with ctx.Pool(4) as pool:
        for o in pool.imap_unordered(roles, [(b, i) for b in B if any(k[0] == b for k in per) for i in range(NS)], chunksize=2):
            for p, c, r, src in o: L[c].setdefault(p, []).append(r)
    for c, ps in L.items():
        st["companies"] += 1
        for p, rs in ps.items():
            nm, how, hit = P[p]; top = hit[0]; st["links"] += 1; st["match_" + how.replace(" ", "_")] += 1; st["tier_" + top["tier"]] += 1
            W.put("links", c, {"from": c, "to": p, "type": "political_exposure", "person_name": nm, "role_here": ", ".join(dict.fromkeys(rs))[:120], "tier": top["tier"], "in_office": True if any(not x["to"] and f"{T0.year - 12}" <= (x["from"] or "") <= DAY and x["tier"] != "family" for x in hit) else False if top["to"] else None, "left_office": top["to"], "match": how, "positions": [{k: v for k, v in x.items() if v and k in ("position", "country", "from", "to", "src")} for x in hit[:4]],
                               "status": "active", "basis": "buckingham_infers", "conf": 0.95 if how == "name and birth month" else 0.5, "method": "full_name+birth_month" if how == "name and birth month" else "full_name+country", "ev": {"src": "public-office-holders", "seen": READ}})
    ix = collections.defaultdict(dict)
    for k, v in PEP.items(): ix[hashlib.sha1(k.encode()).hexdigest()[:2]][k] = v
    for h, v in ix.items(): store.put(f"src/serve/pep/{h}.json.gz", gzip.compress(json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode()))
    print("political exposure", dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
