"""eucoh-v1: who received European Union cohesion money in the 27 countries. Source: European Commission, Kohesio, list of beneficiaries of each country (https://kohesio.ec.europa.eu, "available for download and free reuse", renewed about monthly).
A beneficiary is kept when its number is an organisation's in that country, or its name is an organisation's. Left out: private persons and sole traders under their own name. Prints counts only.   Usage: build_eucoh.py [test] [folder with the files]"""
import collections, csv, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
from firmname import firm
st = collections.Counter(); by = collections.Counter(); W = writer("eucoh-v1"); D = ARGS[0] if ARGS else "/tmp/koh"; os.makedirs(D, exist_ok=True); seen = set()
ALL = "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split(); U = "https://kohesio.ec.europa.eu/api/data/object?id=data/beneficiaries/latest/{}-latest.csv"
def nif_pt(n):   # Portugal: 5 and 6 companies and public bodies, 90, 91, 98, 99 other organisations; 1, 2, 3 and 45 are private persons
    return "PT-NIF:" + n if re.match(r"(5|6|9[0189])\d+$", n) and len(n) == 9 and (11 - sum(int(d) * w for d, w in zip(n, range(9, 1, -1))) % 11) % 11 % 10 == int(n[8]) else None
def cf_it(n):    # Italy: eleven digits with a check digit; a private person's code has sixteen characters
    if not re.match(r"\d{11}$", n): return None
    s = sum(int(d) for d in n[0:10:2]) + sum(sum(divmod(int(d) * 2, 10)) for d in n[1:10:2]); return "IT-CF:" + n if (10 - s % 10) % 10 == int(n[10]) else None
def nif_es(n): return "ES-NIF:" + n if re.match(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]$", n) else None
def afm_gr(n): return "GR-AFM:" + n if re.match(r"(09|99|08|9[0-9])\d{7}$", n) else None   # legal persons begin 09, 99 or 08
def number(c, i):
    i = re.sub(r"[\s.\-/]", "", i.upper()); i = i[2:] if i[:2] == ("EL" if c == "GR" else c) and re.search(r"\d", i) else i
    if c == "PT": return nif_pt(i)
    if c == "IT": return cf_it(i)
    if c == "ES": return nif_es(i)
    if c == "GR": return afm_gr(i)
    if c == "PL": return "PL-NIP:" + i if re.match(r"\d{10}$", i) else None
    if c == "SI": return "SI-TAX:" + i if re.match(r"\d{8}$", i) else None
    if c == "BE": return "BE-KBO:" + i.zfill(10) if re.match(r"0?\d{9}$", i) else None
    if c in ("AT", "HU") or c == "CY" and not re.match(r"HE", i) or c == "SE" and not re.match(r"\d\d[2-9]\d{7}$", i): return None   # the lists of Cyprus and Hungary carry numbers of their own; a Swedish number whose third figure is 0 or 1 is a person's
    try: return foreign.national(c, i)
    except Exception: return None
WORD = re.compile(r"\b(UNIVERSI\w*|ΔΗΜΟΣ|ΔΗΜΟΥ|MUNICIP\w*|COMUNE|COMUNITA|GMINA|POWIAT|OBEC|MESTO|GEMEINDE|STADT|LANDKREIS|ISTITUTO|SCUOLA|INSTITUT\w*|ESCOLA|AGRUPAMENTO|SANTA CASA|CAMARA|FREGUESIA|JUNTA|AYUNTAMIENTO|DIPUTACION|REGIONE|REGION\w*|ONKORMANYZAT\w*|OKTATASI|SZOVETKEZET|EGYESULET|ALAPITVANY|ISKOLA|EGYHAZ\w*|SPOLDZIELNIA|STOWARZYSZENIE|FUNDACJA|SZKOLA|PARAFIA|ZAKLAD|PRZEDSIEBIORSTWO|URZAD|MINISTER\w*|AGENC\w*|CONSORZIO|FONDAZIONE|AZIENDA|ASSOCIA\w*|COOPERATIVA|SOCIETA|IMPRESA|HOSPITAL|OSPEDALE|KLINIK\w*|HOCHSCHULE|VEREIN|VERBAND|KAMMER|CENTRO|CENTRE|CENTER|COLLEGE|COUNCIL|TRUST|KFT|ZRT|NYRT|BT|EOOD|OOD|AD|ET)\b")
for c in ALL:
    p = f"{D}/{c}.csv"
    if not ARGS: curl(U.format(c), 600, p); time.sleep(2)
    n = 0
    for r in csv.DictReader(open(p, encoding="utf-8-sig", errors="replace")):
        n += 1; nm = clean(r["BeneficiaryLabel"]).strip(" ,;\"'"); i = number(c, clean(r["Beneficiary_Local_Identifier"]).split("|")[0]); q = " ".join(norm(nm)); site = clean(r.get("Website")).lower()
        if len(nm) < 3 or not re.search(r"[^\W\d_]{2}", nm): st["no name"] += 1; continue
        org = firm(nm) or WORD.search(q) or bool(re.search(r"(?i)\b(Α\.?Ε\.?|ΕΠΕ|Ι\.?Κ\.?Ε\.?|Ο\.?Ε\.?|Ε\.?Ε\.?)\b|ЕООД|ООД|\bАД\b|ОБЩИНА|УЧИЛИЩЕ|УНИВЕРСИТЕТ", nm)); sure = i and i.split(":")[0] not in ("PL-NIP", "SI-TAX")   # Polish and Slovene tax numbers are given to sole traders too: there the name decides
        if i and not org and i.split(":")[0] not in ("PT-NIF", "ES-NIF", "GR-AFM") and len(q.split()) in (2, 3): st["a number, and a name that reads as a person's: left out"] += 1; continue
        if not sure and not org: st["not surely an organisation: left out"] += 1; continue
        b = company_bid(*i.split(":", 1)) if i else foreign.bid(c, None, nm)[0]
        if b in seen: st["twice"] += 1; continue
        seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [i] if i else None, "country": c, "website": re.sub(r"^https?://", "", site).rstrip("/") or None, "identity": None if i else "unresolved", "eu_funding": "Received cohesion policy money", "ev": {"src": "eu-kohesio", "seen": DAY, "url": "https://kohesio.ec.europa.eu/en/beneficiaries"}}))
        if i: W.put("ids", b, {"id": i, "bid": b, "method": "official_id"}); st["with an official number"] += 1
        st["organisations"] += 1; by[c] += 1
    st[f"{c} read"] = n
print({k: v for k, v in st.items() if " read" not in k}, by.most_common(27), flush=True)
if not TEST and st["organisations"] < 300_000: raise SystemExit("too few: nothing written")
W.close(dict(st))
