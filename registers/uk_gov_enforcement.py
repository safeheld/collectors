"""What UK prosecutors and enforcement bodies have announced about companies, from GOV.UK's own open interface (Open Government Licence): Serious Fraud Office cases and news,
Environment Agency, Competition and Markets Authority, Insolvency Service, Health and Safety Executive, sanctions office. Output src/notices/uk_gov/enforcement.jl.gz. Prints counts only."""
import collections, gzip, html, json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities"))
from concurrent.futures import ThreadPoolExecutor
ORG = {"serious-fraud-office": "UK Serious Fraud Office", "environment-agency": "UK Environment Agency", "competition-and-markets-authority": "UK Competition and Markets Authority", "insolvency-service": "UK Insolvency Service", "health-and-safety-executive": "UK Health and Safety Executive",
       "office-of-financial-sanctions-implementation": "UK Office of Financial Sanctions Implementation", "crown-prosecution-service": "UK Crown Prosecution Service", "gangmasters-and-labour-abuse-authority": "UK Gangmasters and Labour Abuse Authority"}
UA = {"User-Agent": "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com)", "Accept": "application/json"}; st = collections.Counter()
def get(u):
    for t in range(7):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read())
        except Exception as e:
            if getattr(e, "code", 0) in (404, 410): return None
            time.sleep(3 * 2 ** t)
    st["failed"] += 1; return None
def listing(o):
    out, s = [], 0
    while True:
        d = get(f"https://www.gov.uk/api/search.json?filter_organisations={o}&count=500&start={s}&order=-public_timestamp&fields=title,link,public_timestamp,content_store_document_type" + "".join(f"&filter_content_store_document_type[]={t}" for t in ("press_release", "news_story", "sfo_case")))
        R = (d or {}).get("results") or []; out += R; s += 500
        if len(R) < 500: return out
strip = lambda b: re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</(?:p|li|h\d|div)>", "\n", b if isinstance(b, str) else ""))))).strip()
def one(x):
    o, r = x; d = get("https://www.gov.uk/api/content" + r["link"]); time.sleep(.15)
    if not d: return None
    return {"id": d.get("content_id") or r["link"], "authority": ORG[o], "kind": r["content_store_document_type"], "date": (r.get("public_timestamp") or d.get("first_published_at") or "")[:10], "title": r["title"].strip(), "url": "https://www.gov.uk" + r["link"], "topics": [], "text": strip((d.get("details") or {}).get("body"))[:4000]}
def main(orgs=ORG):
    J = [(o, r) for o in orgs for r in listing(o)]; print("announcements", len(J), collections.Counter(ORG[o] for o, _ in J), flush=True)
    with ThreadPoolExecutor(4) as ex: return [r for r in ex.map(one, J) if r]
if __name__ == "__main__":
    import store
    R = main(); print("read", len(R), dict(st), flush=True); assert len(R) > 4000 and st["failed"] < 60
    store.put("src/notices/uk_gov/enforcement.jl.gz", gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in R).encode()))
