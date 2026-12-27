"""atpublic-v1: companies that Austria's public sector controls, at home and abroad (about 2,500 by legal form): the Court of Audit's list of everybody it may audit, renewed twice a year: https://www.data.gv.at/katalog/datasets/be106d29-0fc7-4d22-944e-91e5752ff074 . The constitution, article 126b(2), puts a company under the Court where public bodies
together hold "mindestens 50 vH des Stamm-, Grund- oder Eigenkapitals", run it or control it in fact (https://www.ris.bka.gv.at/Dokumente/Bundesnormen/NOR40110998/NOR40110998.html). The list does not say which body holds the shares, nor how many: that is written as it is, without a figure.
Licence: Creative Commons Attribution 4.0 (licence field of the set).
With the word `parties` (LAWYER: the file of 2021 states no licence, those of 2013 to 2015 say CC BY 3.0 AT): 65 companies in which the SPÖ or the ÖVP, or an organisation close to the party, held at least 5% directly or 10% indirectly.
Only names with a company's legal form are taken; schools, associations of municipalities, funds and chambers are left out. No people. Prints counts only.   Usage: build_atpublic.py [list.csv] [parties [parties.csv]] [test]"""
import collections, csv, io, json, os, re, sys, time, urllib.parse as up
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import dated, foreign, leibid, leinames; from legalname import legal
st = collections.Counter(); API = "https://www.data.gv.at/api/hub/search/search?filter=dataset&limit=5&q="; SET = "be106d29-0fc7-4d22-944e-91e5752ff074"; PAGE = "https://www.data.gv.at/katalog/datasets/" + SET; PARTY = "parties" in ARGS; A = [a for a in ARGS if a != "parties"]
PURL = "https://www.rechnungshof.gv.at/rh/home/was-wir-tun/was-wir-tun_5/was-wir-tun_7/home_7/Beteiligungsunternehmen_2021.csv"
def fetch():
    R = json.loads(curl(API + up.quote("Rechtsträger die der Kontrolle des Rechnungshofes unterliegen"), 60))["result"]["results"]; r = next((r for r in R if SET in json.dumps(r.get("identifier"))), None)
    L = [(l, (x.get("license") or {}).get("resource") or "") for x in (r or {}).get("distributions", []) for l in x.get("download_url") or [] if l.lower().endswith(".csv")]
    if not L or "licenses/by/" not in L[0][1]: raise SystemExit("the list is no longer there as CSV under CC BY: nothing written")
    time.sleep(2); return curl(L[0][0], 120), L[0][0]
RAW, SRC = (open(A[0], "rb").read(), A[0]) if A else fetch(); m = re.search(r"(\d\d)_(\d\d)_(\d\d)\.csv", SRC); AS = f"20{m[3]}-{m[2]}-{m[1]}" if m else DAY
R = list(csv.DictReader(io.StringIO(RAW.decode("utf-8-sig"), newline=""), delimiter=";")); K = "Bezeichnung des Rechtsträgers"
if not R or {K, "Ort", "Land"} - set(R[0]): raise SystemExit(f"columns have changed, nothing written: {list(R[0]) if R else ''}")
LAND = {"Österreich": "AT", "Deutschland": "DE", "Italien": "IT", "Tschechische Republik": "CZ", "Spanien": "ES", "Bulgarien": "BG", "Ungarn": "HU", "Slowakei": "SK", "Serbien": "RS", "Slowenien": "SI", "Frankreich": "FR", "Kroatien": "HR", "Mazedonien": "MK", "Rumänien": "RO", "Bosnien und Herzegowina": "BA", "Polen": "PL", "Türkei": "TR", "Montenegro": "ME", "Russische Föderation": "RU", "Belgien": "BE", "Niederlande": "NL", "Albanien": "AL", "Kosovo": "XK", "Portugal": "PT", "Kuwait": "KW", "Griechenland": "GR", "Georgien": "GE", "Vereinigte Staaten": "US", "Luxemburg": "LU", "China": "CN", "Finnland": "FI", "Aserbaidschan": "AZ", "Litauen": "LT"}
FORM = re.compile(r"(?i)\b(?:ges(?:ellschaft)?\.? ?m\.? ?b\.? ?h|gmbh|g\.m\.b\.h|aktiengesellschaft|ag|kg|og|flexco|gesellschaft mit beschränkter|genossenschaft|e\.? ?gen|s\.?r\.?l|s\.?p\.?a|s\.? ?r\.? ?o|a\.? ?s|d\.? ?o\.? ?o|a\.? ?d|e\.?a\.?d|e\.?o\.?o\.?d|o\.?o\.?d|kft|zrt|nyrt|sp\. ?z ?o\.? ?o|s\.?a\.?|s\.?l\.?|b\.?v\.?|n\.?v\.?|ltd|inc|llc|ooo|d\.? ?d|tov|limited|sarl|s\.?a\.?s)\b\.?")
C = [{"name": clean(r[K]).strip(' "'), "city": clean(r["Ort"]).title() or None, "cc": LAND.get(clean(r["Land"]))} for r in R]; st["bodies on the list"] = len(C); st["left out: country not known to the reader"] = sum(not c["cc"] for c in C)
CO = [c for c in C if c["cc"] and (legal(c["cc"], c["name"])[1] or FORM.search(c["name"]))]; st["companies by legal form"] = len(CO); st["companies abroad"] = sum(c["cc"] != "AT" for c in CO)
if not TEST and (len(C) < 4500 or len(CO) < 2000): raise SystemExit(f"too few: {dict(st)}: nothing written")
PF = []
if PARTY:
    raw = open(A[1], "rb").read() if len(A) > 1 else curl(PURL, 60); PF = [(clean(r["Beteiligungsunternehmen"]), clean(r["Partei"])) for r in csv.DictReader(io.StringIO(raw.decode("mac_roman"), newline=""), delimiter=";")]
    if len(PF) < 40 or {p for _, p in PF} - {"SPÖ", "ÖVP", "FPÖ", "GRÜNE", "NEOS"}: raise SystemExit(f"the party file is not as expected: {len(PF)} {sorted({p for _, p in PF})[:6]}")
N = leinames.load({(c["cc"], c["name"]) for c in CO} | {("AT", re.sub(r" in Liqu\.?$", "", n)) for n, _ in PF}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("atpublic-v1"); seen = set()
def firm(cc, name, city, ev):
    h = N.find(cc, re.sub(r" in Liqu\.?$", "", name))
    if h: st["joined to an LEI"] += 1; return of(h[0]), "country+legal_name_unique", h[2]
    b = foreign.bid(cc, None, name)[0]
    if b not in seen: seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": cc, "city": city, "identity": "unresolved", "ev": ev}))
    return b, "country+name", .85
ev = {"src": "at-court-of-audit", "seen": DAY, "as_of": AS, "url": PAGE}; hand = company_bid("GOV-BODY", "AT|PUBLIC SECTOR"); W.put("entities", hand, {"bid": hand, "kind": "company", "name": "Austrian public sector", "country": "AT", "legal_form": "The federation, states and municipalities of Austria and the bodies under them", "ev": ev}); done = set()
for c in CO:
    b, how, sure = firm(c["cc"], c["name"], c["city"], ev)
    if b in done: continue
    done.add(b); st["links to the public sector"] += 1; link(W, {"from": hand, "to": b, "type": "controls", "role": "Holds at least 50% together, or runs or controls it in fact", "as_of": AS, "status": "active", "basis": "source_states", "conf": min(sure, .95), "method": how, "ev": ev})
for n, p in PF:
    d = "2021-12-31"; e2 = {"src": "at-court-of-audit-parties", "seen": DAY, "as_of": d, "url": PURL}; full = {"SPÖ": "Social Democratic Party of Austria (SPÖ)", "ÖVP": "Austrian People's Party (ÖVP)", "FPÖ": "Freedom Party of Austria (FPÖ)"}.get(p, p); x = company_bid("GOV-BODY", f"AT|PARTY|{p}")
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "company", "name": full, "country": "AT", "legal_form": "Political party", "ev": e2})
    b, how, sure = firm("AT", n, None, e2); st["companies of political parties"] += 1
    link(W, {"from": x, "to": b, "type": "holds_shares", "role": "The party or an organisation close to it: at least 5% directly or 10% indirectly", "as_of": d, "status": dated.WORD, "from_date": d, "said": f"The Austrian Court of Audit lists {n.rstrip('.')} for 2021 among the companies in which the {full}, or an organisation close to it, holds at least 5% directly or 10% indirectly.", "basis": "source_states", "conf": min(sure, .9), "method": how, "ev": e2})
W.close(dict(st))
