"""Offshore companies into the graph: the ICIJ Offshore Leaks Database (Offshore Leaks, Panama, Paradise and Pandora Papers, Bahamas Leaks
and the corporate registries of Malta, Nevis, Aruba, Barbados, Bahamas, Samoa and the Cook Islands), Open Database License. Kept as its own
layer. Each record says which publication it comes from and how current that is. Being named there is not evidence of wrongdoing."""
import collections, csv, gzip, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); F = "/tmp/icij.zip"
for t in range(8):
    subprocess.run(["curl", "-sSL", "--retry", "3", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", F, "https://offshoreleaks-data.icij.org/offshoreleaks/csv/full-oldb.LATEST.zip"])
    try: z = zipfile.ZipFile(F); z.testzip(); break
    except Exception as e: print("again", str(e)[:80]); time.sleep(20)
R = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8", errors="replace"))
ISO = {"BAHAMAS": "BS", "BRITISH VIRGIN ISLANDS": "VG", "MALTA": "MT", "SAINT KITTS AND NEVIS": "KN", "ARUBA": "AW", "PANAMA": "PA", "BARBADOS": "BB", "SEYCHELLES": "SC", "SAMOA": "WS", "NIUE": "NU", "BERMUDA": "BM", "CAYMAN ISLANDS": "KY", "COOK ISLANDS": "CK", "BRITISH ANGUILLA": "AI", "ANGUILLA": "AI", "HONG KONG": "HK", "ISLE OF MAN": "IM", "SINGAPORE": "SG", "MALAYSIA": "MY", "LABUAN": "MY",
       "UNITED KINGDOM": "GB", "JERSEY": "JE", "GUERNSEY": "GG", "BELIZE": "BZ", "RAS AL KHAIMAH": "AE", "DUBAI": "AE", "UNITED ARAB EMIRATES": "AE", "MAURITIUS": "MU", "COSTA RICA": "CR", "URUGUAY": "UY", "NEW ZEALAND": "NZ", "CYPRUS": "CY", "NEVADA": "US", "WYOMING": "US", "DELAWARE": "US", "FLORIDA": "US", "UNITED STATES": "US", "UNITED STATES OF AMERICA": "US", "ST. LUCIA": "LC", "SAINT LUCIA": "LC", "ST. VINCENT AND THE GRENADINES": "VC", "SAINT VINCENT AND THE GRENADINES": "VC",
       "MARSHALL ISLANDS": "MH", "LIBERIA": "LR", "GIBRALTAR": "GI", "LEBANON": "LB", "VANUATU": "VU", "BRUNEI": "BN", "NETHERLANDS": "NL", "LUXEMBOURG": "LU", "IRELAND": "IE", "SWITZERLAND": "CH", "CANADA": "CA", "AUSTRALIA": "AU", "INDIA": "IN", "CHINA": "CN", "JAPAN": "JP", "TAIWAN": "TW", "THAILAND": "TH", "FRANCE": "FR", "GERMANY": "DE", "SPAIN": "ES", "ITALY": "IT", "PORTUGAL": "PT", "BRAZIL": "BR", "ARGENTINA": "AR", "CHILE": "CL", "MEXICO": "MX", "COLOMBIA": "CO", "PERU": "PE", "ECUADOR": "EC",
       "VENEZUELA": "VE", "DOMINICA": "DM", "DOMINICAN REPUBLIC": "DO", "CURAÇAO": "CW", "CURACAO": "CW", "NETHERLANDS ANTILLES": "CW", "ANTIGUA AND BARBUDA": "AG", "TURKS AND CAICOS ISLANDS": "TC", "MONACO": "MC", "LIECHTENSTEIN": "LI", "AUSTRIA": "AT", "BELGIUM": "BE", "SWEDEN": "SE", "NORWAY": "NO", "DENMARK": "DK", "FINLAND": "FI", "RUSSIA": "RU", "RUSSIAN FEDERATION": "RU", "UKRAINE": "UA", "SOUTH AFRICA": "ZA", "NIGERIA": "NG", "KENYA": "KE", "ISRAEL": "IL", "TURKEY": "TR", "PHILIPPINES": "PH", "INDONESIA": "ID", "VIET NAM": "VN", "SAUDI ARABIA": "SA", "QATAR": "QA", "BAHRAIN": "BH", "KUWAIT": "KW", "JORDAN": "JO", "EGYPT": "EG", "GUATEMALA": "GT", "EL SALVADOR": "SV", "HONDURAS": "HN", "NICARAGUA": "NI", "BOLIVIA": "BO", "PARAGUAY": "PY", "PUERTO RICO": "PR", "NAURU": "NR", "STATE OF DELAWARE": "US", "ENGLAND AND WALES": "GB", "SCOTLAND": "GB", "GHANA": "GH", "MOZAMBIQUE": "MZ", "NAMIBIA": "NA", "PAKISTAN": "PK", "SRI LANKA": "LK", "CAMBODIA": "KH", "POLAND": "PL", "CZECH REPUBLIC": "CZ", "HUNGARY": "HU", "GREECE": "GR", "ESTONIA": "EE", "LATVIA": "LV", "LITHUANIA": "LT", "TRINIDAD AND TOBAGO": "TT", "JAMAICA": "JM", "GRENADA": "GD", "CAYMAN": "KY", "NEVIS": "KN", "COOKISLANDS": "CK", "SOUTH DAKOTA": "US", "TEXAS": "US", "ALASKA": "US", "NEW YORK": "US", "US VIRGIN ISLANDS": "VI", "KOREA, REPUBLIC OF": "KR", "SOUTH KOREA": "KR"}
MON = {m: f"{i:02d}" for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
def date(x):
    m = re.match(r"(\d{1,2})-([A-Z]{3})-(\d{4})$", (x or "").upper().strip())
    return f"{m.group(3)}-{MON[m.group(2)]}-{m.group(1).zfill(2)}" if m and m.group(2) in MON and "1700" < m.group(3) < "2027" else None
clean = lambda x: " ".join((x or "").split())
def upto(v): m = re.search(r"(early |late )?(\d{4})", v or ""); return m.group(0) if m else "2016"
URL = "https://offshoreleaks.icij.org/nodes/"
W = Writer("icij-v1", ["entities", "ids", "links"]); ent, who = {}, {}; missing = collections.Counter(); names = collections.defaultdict(set)
addr = {x["node_id"]: clean(x["address"])[:200] for x in R("nodes-addresses.csv")}; at = {}; rel = []
for x in R("relationships.csv"):
    if x["rel_type"] == "registered_address": at.setdefault(x["node_id_start"], x["node_id_end"])
    elif x["rel_type"] in ("officer_of", "intermediary_of", "underlying", "connected_to", "same_company_as", "same_id_as"): rel.append((x["node_id_start"], x["node_id_end"], x["rel_type"], clean(x["link"]), x["status"], date(x["start_date"]), date(x["end_date"]), x["sourceID"]))
print("addresses", len(addr), "relations", len(rel), flush=True)
BEARER = re.compile(r"\b(BEARER|EL PORTADOR|AL PORTADOR|PORTADOR)\b"); bn = {x["node_id"] for x in R("nodes-officers.csv") if BEARER.search(" ".join(norm(x["name"])))}; bearer = {b for a, b, *_ in rel if a in bn}
for x in R("nodes-entities.csv"):
    n, nm = x["node_id"], clean(x["name"])
    if len(nm) < 2 or re.match(r"^(NO NAME|N/?A|UNKNOWN|TO BE (NAMED|ADVISED)|NONE)\b", nm.upper()): st["no_name"] += 1; continue
    j = clean(x["jurisdiction_description"]).upper(); c = ISO.get(j)
    if not c and j not in ("", "UNDETERMINED"): missing[j] += 1
    b = company_bid("ICIJ", n); ent[n] = b; to = upto(x["valid_until"]); s = clean(x["status"]) or None; dead = date(x["struck_off_date"]) or date(x["inactivation_date"])
    reg = clean(x["ibcRUC"]) or None; old = [v for v in dict.fromkeys(clean(v) for v in (x["former_name"], x["original_name"])) if v and v.upper() != nm.upper()]
    e = {"bid": b, "kind": "company", "name": nm, "ids": [f"ICIJ:{n}"], "country": c, "reg_no": reg, "legal_form": clean(x["company_type"]) or None, "status": f"{s or ('Inactive' if dead else 'On file')} (data to {to})", "founded": date(x["incorporation_date"]), "dissolved": dead, "address": clean(x["address"])[:200] or addr.get(at.get(n)) or None,
         "former_names": old or None, "linked_countries": [v for v in (x["country_codes"] or "").split(";") if v][:6] or None, "bearer_shares": n in bearer or None, "leak": x["sourceID"], "ev": {"src": "icij-offshore-leaks", "seen": DAY, "as_of": to, "file": x["sourceID"], "url": URL + n}}
    W.put("entities", b, {k: v for k, v in e.items() if v}); W.put("ids", b, {"id": f"ICIJ:{n}", "bid": b, "method": "official_id"}); st["companies"] += 1; k = key(c, nm)
    if k: names[k].add(b)
print("companies", dict(st), "countries not mapped", missing.most_common(40), flush=True)
ORG = re.compile(r"\b(LTD|LIMITED|LLC|INC|CORP|CORPORATION|PLC|SA|S A|AG|GMBH|BV|NV|LLP|LP|TRUST\w*|FOUNDATION|FUND|BANK|HOLDINGS?|COMPANY|CO|NOMINEES?|SERVICES|SECRETAR\w+|MANAGEMENT|INVESTMENTS?|GROUP|PARTNERS|ASSOCIATES|INTERNATIONAL|CONSULT\w*|FIDUCIA\w*|SARL|SRL|SPA|PTE|SDN|BHD|DIRECTORS|ENTERPRISES?|CAPITAL|VENTURES|STIFTUNG|ADVISORS?|SOLUTIONS|COUNCIL|LAW|OFFICE|SOCIETE|SOCIEDAD|DEPARTMENT|MINISTRY|GOVERNMENT)\b")
for f in ("nodes-officers.csv", "nodes-intermediaries.csv", "nodes-others.csv"):
    for x in R(f):
        n, nm = x["node_id"], clean(x["name"]); u = " ".join(norm(nm))
        if len(u) < 4 or n in ent: continue
        if BEARER.search(u): who[n] = "BEARER"; continue
        cc = [v for v in (x["country_codes"] or "").split(";") if re.match(r"[A-Z]{3}$", v)]; ev = {"src": "icij-offshore-leaks", "seen": DAY, "as_of": upto(x["valid_until"]), "file": x["sourceID"], "url": URL + n}
        if f != "nodes-officers.csv" or ORG.search(u):
            b = company_bid("ICIJ", n); e = {"bid": b, "kind": "company", "name": nm, "country": ISO.get(clean(x["countries"]).upper()), "identity": "unresolved", "leak": x["sourceID"], "ev": ev}; st["corporate_parties"] += 1
        else: b = person_bid("ICIJ:" + n); e = {"bid": b, "kind": "person", "name": nm.title() if nm.isupper() else nm, "country": ISO.get(clean(x["countries"]).upper()), "method": "source_node", "leak": x["sourceID"], "ev": ev}; st["people"] += 1
        who[n] = b; W.put("entities", b, {k: v for k, v in e.items() if v})
OWN = re.compile(r"shareholder|owner|beneficiary|principal|stockholder|partner|member", re.I); UBO = re.compile(r"ultimate beneficial|beneficial owner|beneficiary", re.I); done = set()
for a, b, t, link, s, d0, d1, src in rel:
    x, y = who.get(a) or ent.get(a), ent.get(b)
    if x == "BEARER": st["bearer_shares"] += 1; continue
    if not x or not y or x == y: st["loose"] += 1; continue
    if t in ("same_company_as", "same_id_as"):
        if x[:2] != "co" or a not in ent: continue
        l = {"type": "same_as", "state": "stated", "method": "icij_same_company", "conf": 0.95}; st["same_company"] += 1
    elif t == "intermediary_of" or link in ("registered agent of",): l = {"type": "intermediary_of", "role": link[:1].upper() + link[1:].removesuffix(" of") if link else "Intermediary"}; st["intermediaries"] += 1
    elif t in ("underlying", "connected_to"): l = {"type": "connected_to", "role": link or t}; st["connections"] += 1
    else:
        r = re.sub(r"\s+of$", "", link or "officer", flags=re.I); r = r[:1].upper() + r[1:]
        if UBO.search(link): l = {"type": "beneficial_owner_of", "control": [r]}; st["beneficial_owners"] += 1
        elif OWN.search(link): l = {"type": "controls", "control": [r]}; st["owners"] += 1
        else: l = {"type": "officer_of", "role": r}; st["officers"] += 1
    if (x, y, l["type"], l.get("role"), str(l.get("control"))) in done: continue
    done.add((x, y, l["type"], l.get("role"), str(l.get("control"))))
    l = {"from": x, "to": y, **l, "from_date": d0, "to_date": d1, "status": "ended" if d1 or s == "Resigned" else "historic", "basis": "source_states", "conf": l.get("conf", 0.8), "ev": {"src": "icij-offshore-leaks", "seen": DAY, "file": src or None, "url": URL + b}}
    l = {k: v for k, v in l.items() if v is not None}; W.put("links", y, l)
    if shard(x) != shard(y): W.put("links", x, l)
# an LEI record in the same country with the same legal name, unique on both sides, is the same company
lei = collections.defaultdict(set)
for i in range(NS):
    d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"src":"gleif"' not in line: continue
        e = json.loads(line); k = key((e.get("country") or "")[:2], e.get("name"))
        if k in names: lei[k].add(e["bid"])
for k, v in lei.items():
    if len(v) != 1 or len(names[k]) != 1 or len(k) < 9: st["lei_ambiguous"] += 1; continue
    a, c = next(iter(v)), next(iter(names[k])); l = {"from": a, "to": c, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.9, "method": "country+unique_legal_name", "ev": {"src": "buckingham-resolver", "seen": DAY}}
    W.put("links", a, l); st["joined_to_lei"] += 1
    if shard(a) != shard(c): W.put("links", c, l)
print("offshore", dict(st), flush=True); W.close(dict(st))
