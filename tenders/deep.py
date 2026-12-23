"""Public notices only. 1: the full published text of named UK tenders. 2: every open UK tender for data, intelligence, checking or screening, wide net, with value and deadline.
3: who won such work in the UK in the last three years and for how much. 4: the same kind of open notices in the EU. Prints public notice text; stores the lists."""
import collections, datetime, gzip, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk", "Accept": "application/json"}; F = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"; now = datetime.datetime.utcnow()
def get(u, data=None, h=UA):
    for t in range(6):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=120).read())
        except Exception as e:
            if "404" in str(e): return None
            time.sleep(15 * (t + 1))
flat = lambda s, n=6000: re.sub(r"\s+", " ", str(s or ""))[:n]
for o in sys.argv[1].split(","):
    d = get(f"{F}/{o}")
    for r in (d or {}).get("releases", [])[-1:]:
        t = r.get("tender") or {}; print("\n#### NOTICE", o, flat(t.get("title")), "|", (r.get("buyer") or {}).get("name"), "| tags", r.get("tag"), "| value", t.get("value"), "| deadline", (t.get("tenderPeriod") or {}).get("endDate"), "| questions by", (t.get("enquiryPeriod") or {}).get("endDate"), "| method", t.get("procurementMethodDetails"), flush=True)
        print("TEXT", flat(t.get("description")))
        for l in t.get("lots") or []: print("LOT", l.get("id"), "period", l.get("contractPeriod"), "renewal", flat(l.get("renewal"), 300), "sme", l.get("suitability"), "criteria", flat(l.get("awardCriteria"), 1500), "conditions", flat(l.get("selectionCriteria"), 1500))
        print("SELECTION", flat(t.get("selectionCriteria"), 1500)); print("DOCS", [(x.get("documentType"), flat(x.get("title") or x.get("description"), 100), x.get("url")) for x in t.get("documents") or []][:12]); print("SUBMIT", flat(t.get("submissionMethodDetails"), 400), "| planning", flat(r.get("planning"), 600))
    time.sleep(2)
YES = re.compile(r"due diligence|beneficial owner|ownership data|corporate (data|intelligence|information|database)|company (data|information|intelligence|check|search)|business (data|information|intelligence) (service|subscription|database)|sanction|adverse media|media (monitoring|intelligence)|\bkyc\b|\bkyb\b|know your|counterpart|supplier (risk|intelligence|assurance|data)|third[- ]party risk|supply chain (risk|intelligence|mapping|visib|transparen|data)|financial crime|money laundering|\baml\b|fraud (data|intelligence|analytics|detection|prevention|risk)|risk intelligence|threat intelligence|open source intelligence|\bosint\b|investigat\w* (data|tool|platform|software|case)|export control|trade (data|intelligence|statistics)|customs data|economic crime|counter[- ]fraud|entity resolution|network analytics|graph (analytics|database)|crypto|blockchain|digital asset|virtual asset|illicit|modern slavery|\besg\b|credit (reference|check|risk|report|data)|financial (data|information|standing|health|viability)|market (data|intelligence)|transaction data|data (subscription|supply|licen[cs]e|enrichment|matching)|address data|gazetteer|insolvenc|company accounts|licen[cs]ing (data|register)|register of", re.I)
NO = re.compile(r"cancer|newborn|pharmac|clinical|dental|cervical|bowel|breast|antenatal|asbestos|tubercul|genom|radiolog|patholog|catering|cleaning services|grounds maintenance|roof|scaffold|playground|school meals|domiciliary|residential care", re.I)
OPEN, WON = {}, []; pages = 0
def walk(stage, days, step):
    global pages
    for back in range(0, days, step):
        a, b = now - datetime.timedelta(days=back + step), now - datetime.timedelta(days=back); u = f"{F}?stages={stage}&limit=100&updatedFrom={a:%Y-%m-%dT%H:%M:%S}&updatedTo={b:%Y-%m-%dT%H:%M:%S}"
        while u:
            d = get(u)
            if not d: break
            pages += 1; yield from d.get("releases", []); u = (d.get("links") or {}).get("next"); time.sleep(1.2)
val = lambda v: (v or {}).get("amountGross") or (v or {}).get("amount")
for r in walk("tender", 130, 2):
    t = r.get("tender") or {}; x = f"{t.get('title', '')} {t.get('description', '')}"; e = ((t.get("tenderPeriod") or {}).get("endDate") or "")[:10]
    if e < f"{now:%Y-%m-%d}" or not YES.search(x) or NO.search(x): continue
    OPEN[r["ocid"]] = [e, val(t.get("value")), (r.get("buyer") or {}).get("name"), flat(t.get("title"), 140), YES.search(x).group(0).lower(), flat(t.get("description"), 420)]
print("\n#### OPEN UK", len(OPEN), "pages", pages, flush=True)
for k, v in sorted(OPEN.items(), key=lambda z: -(z[1][1] or 0)): print("OPEN", k, *v[:5], "|", v[5][:330], flush=True)
for r in walk("award", int(sys.argv[2]), 7):
    t = r.get("tender") or {}; x = f"{t.get('title', '')} {t.get('description', '')}"
    if not YES.search(x) or NO.search(x): continue
    for a in r.get("awards") or []:
        S = [s.get("name") for s in a.get("suppliers") or []]
        if S: WON.append([(a.get("date") or r.get("date") or "")[:10], val(a.get("value")) or val(t.get("value")), (r.get("buyer") or {}).get("name"), S[:4], flat(a.get("title") or t.get("title"), 130), YES.search(x).group(0).lower(), r["ocid"], (r.get("bids") or {}).get("statistics")])
print("\n#### WON UK", len(WON), "pages", pages, flush=True)
for w in sorted(WON, key=lambda z: -(z[1] or 0))[:260]: print("WON", *w, flush=True)
store.put("src/tenders/deep_uk.json.gz", gzip.compress(json.dumps({"at": now.isoformat(), "open": OPEN, "won": WON}, ensure_ascii=False).encode()))
try:
    out = {}
    for q in ('FT ~ "due diligence" AND FT ~ "data"', 'FT ~ "beneficial ownership"', 'FT ~ "sanctions screening"', 'FT ~ "adverse media"', 'FT ~ "money laundering"', 'FT ~ "company database"', 'FT ~ "blockchain analytics"', 'FT ~ "blockchain analysis"', 'FT ~ "crypto-asset"', 'FT ~ "open source intelligence"', 'FT ~ "supply chain risk"', 'FT ~ "ESG data"', 'FT ~ "business information" AND FT ~ "subscription"', 'FT ~ "corporate data"', 'FT ~ "ownership structure" AND FT ~ "data"'):
        body = {"query": q + f" AND publication-date>={now - datetime.timedelta(days=100):%Y%m%d}", "fields": ["publication-number", "notice-title", "buyer-name", "deadline-receipt-tender-date-lot", "estimated-value-lot", "buyer-country", "notice-type"], "limit": 100}
        d = get("https://api.ted.europa.eu/v3/notices/search", json.dumps(body).encode(), {**UA, "Content-Type": "application/json"})
        for n in (d or {}).get("notices", []):
            tt = n.get("notice-title") or {}; ti = tt.get("eng") or next(iter(tt.values()), ""); bn = n.get("buyer-name") or {}; b = next(iter(bn.values()), [""]) if isinstance(bn, dict) else bn; e = str((n.get("deadline-receipt-tender-date-lot") or [""])[0])[:10]
            if e >= f"{now:%Y-%m-%d}": out[n["publication-number"]] = [e, n.get("estimated-value-lot"), b[0] if isinstance(b, list) else b, flat(ti, 170), q[:44]]
        time.sleep(1)
    print("\n#### OPEN EU", len(out)); [print("EU", k, *v, flush=True) for k, v in sorted(out.items(), key=lambda z: z[1][0])]
except Exception as e: print("TED", type(e).__name__, str(e)[:200])
