"""Open public tenders that Buckingham can bid for: UK Find a Tender (OCDS API) and EU TED, filtered by keyword.
Prints public notice details only (title, buyer, value, deadline, link) and stores the list for the build register."""
import json, re, sys, os, time, urllib.request, urllib.parse, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0", "Accept": "application/json"}
KW = re.compile(r"due diligence|beneficial owner|ownership data|corporate (data|intelligence|database)|company (data|information|intelligence)|business intelligence data|"
                r"sanction|screening|\bkyc\b|\bkyb\b|know your (customer|business)|counterpart|supplier risk|third[- ]party risk|supply chain (risk|intelligence|due)|"
                r"financial crime|money laundering|\baml\b|fraud (data|intelligence|analytics)|risk intelligence|investigat\w+ (data|tool|platform)|open source intelligence|osint|"
                r"\bESG\b.{0,30}(data|risk|rating|screen|research)|controvers(y|ies) (data|monitor|screen)|forced labou?r|modern slavery (risk|screen|data)|human rights due diligence|supplier (screening|assurance|mapping|due diligence)|politically exposed|adverse media|crypto.?asset|blockchain|asset (tracing|recovery)|foreign (ownership|investment) (risk|screen|data)|"
                r"export control|trade (data|intelligence|analytics)|customs data|economic crime|counter[- ]fraud|entity resolution|network analytics|graph analytics", re.I)
now = datetime.datetime.utcnow(); hits = []
NOT = re.compile(r"health|clinical|patient|cancer|newborn|pharmac|nhs|hearing|vision|dental|screening programme|drug|alcohol|asbestos|cervical|bowel|breast|antenatal|eye|tb |tuberculosis", re.I)
def get(u, data=None, headers=UA):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, data=data, headers=headers), timeout=120).read())
# UK Find a Tender: walk the last 120 days one day at a time (the API pages within a window)
pages = 0
for back in range(120):
    a = now - datetime.timedelta(days=back + 1); b = now - datetime.timedelta(days=back)
    cursor = (f"https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?limit=100"
              f"&updatedFrom={a.strftime('%Y-%m-%dT%H:%M:%S')}&updatedTo={b.strftime('%Y-%m-%dT%H:%M:%S')}")
    while cursor:
        d = None
        for attempt in range(6):
            try: d = get(cursor); break
            except Exception as e:
                if "429" in str(e): time.sleep(20 * (attempt + 1)); continue
                print("FTS error", type(e).__name__, str(e)[:80], flush=True); break
        if d is None: break
        pages += 1
        for r in d.get("releases", []):
            if not any(x.startswith(("tender", "planning")) for x in r.get("tag") or []) or "tenderCancellation" in r["tag"]: continue   # the stage filter of the site leaves out early notices
            t = r.get("tender") or {}; txt = f"{t.get('title','')} {t.get('description','')}"
            m = KW.search(txt)
            if not m or NOT.search(txt): continue
            dl = (t.get("tenderPeriod") or {}).get("endDate") or ""
            if dl and dl[:10] < now.strftime("%Y-%m-%d"): continue
            v = (t.get("value") or {}).get("amountGross") or (t.get("value") or {}).get("amount")
            hits.append({"src": "UK Find a Tender", "title": t.get("title"), "buyer": (r.get("buyer") or {}).get("name"), "value": v, "deadline": dl[:10],
                         "url": f"https://www.find-tender.service.gov.uk/procurement/{r.get('ocid')}", "match": m.group(0)})
        cursor = (d.get("links") or {}).get("next")
        time.sleep(2)
print("FTS pages", pages, flush=True)
# EU TED search API (open notices)
try:
    q = {"query": 'FT IN ("due diligence" "beneficial ownership" "sanctions screening" "know your customer" "financial crime" "money laundering" "supply chain risk" "company data" "risk intelligence" "corporate intelligence" "ESG data" "ESG risk" "forced labour" "supply chain due diligence" "supplier risk" "adverse media" "blockchain analytics") AND deadline-receipt-tender-date-lot>=today()',
         "fields": ["publication-number", "notice-title", "buyer-name", "deadline-receipt-tender-date-lot", "estimated-value-lot", "buyer-country"], "limit": 250, "page": 1}
    d = get("https://api.ted.europa.eu/v3/notices/search", json.dumps(q).encode(), {**UA, "Content-Type": "application/json"})
    for n in d.get("notices", []):
        tt = n.get("notice-title") or {}; title = tt.get("eng") or next(iter(tt.values()), "") if isinstance(tt, dict) else str(tt)
        bn = n.get("buyer-name") or {}; buyer = (bn.get("eng") or next(iter(bn.values()), [""])) if isinstance(bn, dict) else bn
        if not KW.search(str(title)) or NOT.search(str(title)): continue
        hits.append({"src": "EU TED", "title": title, "buyer": buyer[0] if isinstance(buyer, list) else buyer, "value": n.get("estimated-value-lot"),
                     "deadline": str((n.get("deadline-receipt-tender-date-lot") or [""])[0])[:10], "country": n.get("buyer-country"),
                     "url": f"https://ted.europa.eu/en/notice/-/detail/{n.get('publication-number')}"})
    print("TED notices", len(d.get("notices", [])), flush=True)
except Exception as e: print("TED error", type(e).__name__, str(e)[:120], flush=True)
seen = set(); out = []
for h in hits:
    k = (h["title"], h["buyer"])
    if k in seen: continue
    seen.add(k); out.append(h)
out.sort(key=lambda h: h.get("deadline") or "9")
for h in out: print("TENDER", json.dumps(h, ensure_ascii=False, default=str), flush=True)
store.put(f"src/tenders/open-{now.strftime('%Y-%m-%d')}.json", json.dumps(out, ensure_ascii=False, default=str).encode())
print("open matching tenders", len(out))
