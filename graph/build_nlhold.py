"""nlhold-v1: who holds 3% or more of companies listed in the Netherlands, from the register of substantial holdings of the financial markets authority (AFM), one whole
file, new every day. https://www.afm.nl/nl-nl/sector/registers/meldingenregisters/substantiele-deelnemingen  AFM allows its information to be copied and passed on,
in whole or part, with express mention of the AFM as source. The latest report of each holder in each company stands; a report at nought is kept as ended.
Company number: the Dutch trade register (KvK) number the file gives. Counts only are printed. Run: python3 build_nlhold.py [file] [test]"""
import os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import foreign
F = ARGS[0] if ARGS else "/tmp/nlhold.csv"; URL = "https://www.afm.nl/nl-nl/sector/registers/meldingenregisters/substantiele-deelnemingen"; st = collections.Counter()
if not os.path.exists(F): open(F, "wb").write(curl("https://www.afm.nl/export.aspx?type=1331d46f-3fb6-4a36-b903-9584972675af&format=csv"))
pct = lambda x: float(x.replace("%", "").replace(".", "").replace(",", ".")) if re.fullmatch(r"\s*[\d.]+(,\d+)?\s*%\s*", x or "") else None
FIRM = re.compile(r"\b(N\.?V\.?|B\.?V\.?|S\.?A\.?|S\.?E\.?|AG|GmbH|plc|S\.?p\.?A\.?|SARL|S\.?[àa]\.? ?r\.?l\.?|AB|ASA|Oyj?|Stichting|Fund|Funds|Fonds|Bank|Trust|Capital|Holding\w*|Invest\w*|Management|Partners\w*|Asset|Advis\w+|Group|Groep|Beheer|Pensioen\w*|"
                  r"Vereniging|Staat|State|Ministry|Kingdom|Government|Coöperat\w+|Cooperat\w+|Maatschappij|Participat\w+|Ltd|Limited|Inc|LLC|L\.?P\.?|LLP|Corp\w*|Company|Authority|Foundation|Treasury|Securities|Financ\w*|Master|Global|Stg|SCA|Ltda|Recursos|Majesty|Agache|CNCE|Candriam|Mirova|NLFI|Unionen)\b", re.I)
L, KV, KIND = {}, {}, {}
# most of what is held on a listed Dutch company stands under its global company number (LEI): the LEI record that carries the same trade register number, or is the only Dutch one of exactly that name, is the company
import gzip, json; NUM, NAM = collections.defaultdict(dict), collections.defaultdict(set)
def gleif():
    for i in range(NS) if not TEST or os.environ.get("GLEIF") else ():
        d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if '"src":"gleif"' in line and '"country":"NL' in line: yield json.loads(line)
for e in gleif():
    k = " ".join(norm(e.get("name"))); NAM[k].add((e["bid"], tuple(e["ids"][:1]))); n = str((e.get("ids") or ["", ""])[1:2] or "").strip("[]'").partition(":")[2]; n = re.sub(r"\D", "", n)
    if n: NUM[n.zfill(8)][e["bid"]] = (k, e["ids"][0])
if not TEST and len(NUM) < 50000: raise SystemExit(f"only {len(NUM)} Dutch LEI records read: nothing written")
def issuer(co):   # (record, method, its LEI)
    k = " ".join(norm(co)); C = NUM.get(KV.get(co)) or {}; same = [b for b, (n, _) in C.items() if n == k]; b = same[0] if len(same) == 1 else next(iter(C)) if len(C) == 1 else None
    if b: return b, "official_id_crossref", C[b][1]
    if len(NAM.get(k, ())) == 1 and co not in KV: b, ids = next(iter(NAM[k])); return b, "country+exact_legal_name_unique", ids[0]
    return (company_bid("NL-KVK", KV[co]), "official_id", None) if co in KV else (foreign.bid(None, None, co)[0], "name_only", None)
for r in csv.DictReader(open(F, encoding="cp1252", newline=""), delimiter=";"):
    d, co, who = (r["Datum meldingsplicht"] or "")[:10], clean(r["Uitgevende instelling"]), clean(r["Meldingsplichtige"]); st["rows"] += 1
    if not re.match(r"(19|20)\d\d-", d) or not co or not who or co == who: continue
    if clean(r["Kvk-nr"]): KV[co] = clean(r["Kvk-nr"]).zfill(8)
    k = (co, who); w = r["Soort aandeel procentuele verdeling"]; v = pct(r["Totale deelneming"])
    if k not in L or d > L[k]["d"]: L[k] = {"d": d}
    if d == L[k]["d"] and v is not None: L[k][w] = max(v, L[k].get(w, 0))
W = writer("nlhold-v1"); seen = set(); ev = {"src": "nl-afm", "seen": DAY, "url": URL}
for (co, who), h in L.items():
    cap, vote = h.get("Kapitaalbelang"), h.get("Stemrecht"); b, how, lei = issuer(co); known = co in KV or lei; I = [x for x in (lei, f"NL-KVK:{KV[co]}" if co in KV else None) if x]
    if b not in seen:
        seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": co, "country": "NL" if known else None, "ids": I, "identity": None if known else "unresolved", "listed_note": "Shares traded on a Dutch market", "ev": ev})); st["companies"] += 1; st["joined to the record held, by " + how] += bool(lei)
        if co in KV: W.put("ids", b, {"id": f"NL-KVK:{KV[co]}", "bid": b, "method": how})
    if FIRM.search(who) or is_org(who):
        x = foreign.bid(None, None, who)[0]; meth, conf = "country+name", 0.6; rec = {"bid": x, "kind": "company", "name": who, "identity": "unresolved", "ev": ev}; st["holders that are firms"] += 1
    else: x = person_bid(f"NL-PERSON-LOCAL:{b}|{' '.join(norm(who))}"); meth, conf = "unresolved_local", 0.5; rec = {"bid": x, "kind": "person", "name": who, "method": "unresolved_local"}; st["holders that are people"] += 1
    if x not in seen: seen.add(x); W.put("entities", x, rec)
    top = max(cap or 0, vote or 0); live = top >= 3; big = top >= 25; st["current holdings" if live else "ended or below 3%"] += 1; st["25% or more"] += big
    if live: st.setdefault("_", 0); KIND.setdefault(b, 1)
    link(W, {"from": x, "to": b, "type": "controls" if big else "holds_shares", "role": "Shareholder", "share_pct": cap or None if big else None, "pct": None if big else cap, "votes_band": f"{vote:g}%" if vote and vote != cap else None, "as_of": h["d"], "status": "active" if live else "ended", "basis": "source_states", "conf": conf, "method": meth, "ev": ev})
st.pop("_", None); st["companies with a current holder"] = len(KIND)
if not TEST and st["companies"] < 80: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
