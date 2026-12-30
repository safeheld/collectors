"""Where companies publish their own yearly report or list of subsidiaries as a PDF: the addresses only, from the index of Common Crawl's newest open copies of the web (https://commoncrawl.org, no page of it is read). The report is then read from the
company's own website (registers/annual_read.py). Why: Germany's groups are missing from the public index of electronic reports, and private groups everywhere (DEKRA, for one) are in no such index, yet their reports name every company they own (Germany: Commercial Code sections 285 and 313).
Up to eight addresses a website. Output src/annual/urls/<job>.jl.gz. Prints counts only. Usage: annual_urls.py <job> <jobs> [trial: index file numbers]"""
import collections, gzip, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import duckdb
D = "https://data.commoncrawl.org/"; J, N = int(sys.argv[1]), int(sys.argv[2]); TRIAL = [int(x) for x in sys.argv[3:]]; st = collections.Counter()
def web(u):
    for t in range(8):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "BuckinghamIntelligence/1.0"}), timeout=90).read()
        except Exception as e: err = e; time.sleep(15 * (t + 1))
    raise SystemExit(f"{u}: {err}")
S = r"(?:[-_. +]|%20)*"
LIST = rf"anteilsbesitz|anteilsliste|beteiligungsliste|list{S}of{S}(?:the{S})?(?:shareholdings|subsidiar|group{S}compan)|shareholdings{S}(?:list|pursuant|of)|(?:principal|significant|main){S}subsidiar|subsidiar(?:y|ies){S}list|related{S}undertakings|liste{S}des{S}filiales|elenco{S}(?:delle{S})?partecipazioni"
YEAR = rf"konzernabschluss|konzernbericht|gesch(?:ae|a|ä|%C3%A4|a%CC%88)fts?bericht|jahresfinanzbericht|jahresabschluss|annual{S}(?:financial{S})?(?:report|accounts)|integrated{S}(?:annual{S})?report|universal{S}registration|document{S}d?.{{0,3}}enregistrement|rapport{S}(?:annuel|financier)|comptes{S}consolid|informe{S}(?:financiero{S})?anual|cuentas{S}anuales|bilancio{S}consolidato|relazione{S}finanziaria|jaarverslag|jaarrekening|(?:å|a|%C3%A5)rsredovisning|(?:å|a|%C3%A5)rsrapport|vuosikertomus|relat(?:o|ó|%C3%B3)rio.{{0,6}}(?:contas|anual)|(?:consolidated{S})?financial{S}statements|form{S}20-?f"
K = int(os.environ.get("CRAWLS") or 3); CS = [x.decode() for x in sorted(set(re.findall(rb"CC-MAIN-20\d\d-\d\d(?!\d)", web(D + "crawl-data/index.html"))), reverse=True)[:K]]; P = []
for x in CS: P.append([l for l in gzip.decompress(web(D + f"crawl-data/{x}/cc-index-table.paths.gz")).decode().split() if "subset=warc" in l])
print(CS, "index files", [len(p) for p in P], flush=True); WORK = [(k, i) for k, p in enumerate(P) for i in (TRIAL or range(J, len(p), N))]
c = duckdb.connect(); c.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000; SET threads=3; SET enable_progress_bar=false"); B = collections.defaultdict(dict); T0 = time.time()
RL, RY = re.compile("(?i)" + LIST), re.compile(r"20[12]\d")
def rank(u):   # a list of subsidiaries first, then the newest year named in the address
    y = max((int(x) for x in RY.findall(u) if int(x) < 2028), default=0); return (0 if RL.search(u) else 1, -y, len(u))
for k, i in WORK:
    for t in range(8):
        try:
            R = c.execute("select coalesce(url_host_private_domain, url_host_name), url from read_parquet(?) where content_mime_detected = 'application/pdf' and fetch_status = 200 and regexp_matches(url_path, ?)", [D + P[k][i], "(?i)(?:" + LIST + "|" + YEAR + ")"]).fetchall(); break
        except Exception as e: print("waiting", i, str(e)[-90:], flush=True); time.sleep(30 * (t + 1))
    else: st["files_not_read"] += 1; continue
    for d, u in R:
        y = [int(x) for x in RY.findall(u)]; st["addresses"] += 1
        if not RL.search(u) and y and max(y) < 2024: st["old"] += 1; continue
        B[d][u] = 1
        if len(B[d]) > 40: B[d] = dict.fromkeys(sorted(B[d], key=rank)[:8], 1)
    st["files"] += 1; print("copy", k, "file", i, dict(st), "websites", len(B), int(time.time() - T0), "s", flush=True)
O = [[d, sorted(u, key=rank)[:8]] for d, u in sorted(B.items())]; print("websites", len(O), "with a list of subsidiaries", sum(bool(RL.search(u[0])) for _, u in O), dict(st), collections.Counter(d.rsplit(".", 1)[-1] for d, _ in O).most_common(14), flush=True)
if TRIAL: sys.exit()
import store
if st["files_not_read"] > 3 * K: raise SystemExit("too many index files not read")
store.put(f"src/annual/urls/{J:02d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in O).encode()))
