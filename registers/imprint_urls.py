"""Where the legal notice of each German-speaking company website is: the addresses only, from the index of Common Crawl's newest open copy of the web (https://commoncrawl.org, no page of it is read). The notice itself is then read from the company's own
website (reg-imprint.yml). One address per website, the shortest. Output src/imprint/urls/<part of 64>/<job>.jl.gz. Prints counts only. Usage: imprint_urls.py <job> <jobs> [trial: part numbers]"""
import collections, gzip, hashlib, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities"))
import duckdb
D = "https://data.commoncrawl.org/"; J, N = int(sys.argv[1]), int(sys.argv[2]); TRIAL = [int(x) for x in sys.argv[3:]]; st = collections.Counter()
def web(u):
    for t in range(8):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "BuckinghamIntelligence/1.0"}), timeout=90).read()
        except Exception as e: err = e; time.sleep(15 * (t + 1))
    raise SystemExit(f"{u}: {err}")
K = int(os.environ.get("CRAWLS") or 1); CS = [x.decode() for x in sorted(set(re.findall(rb"CC-MAIN-20\d\d-\d\d(?!\d)", web(D + "crawl-data/index.html"))), reverse=True)[:K]]; P = []   # each copy holds another part of the web: the newest is read first and its address stays
for x in CS: P.append([l for l in gzip.decompress(web(D + f"crawl-data/{x}/cc-index-table.paths.gz")).decode().split() if "subset=warc" in l])
print(CS, "index files", [len(p) for p in P], flush=True); WORK = [(k, i) for k, p in enumerate(P) for i in (TRIAL or range(J, len(p), N))]
c = duckdb.connect(); c.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000; SET threads=2; SET enable_progress_bar=false"); B = {}
PATH_TR = r'(?i)bilgi[-_]?toplum'   # Turkey: the page of "information society services" on which larger companies must name their board (Commercial Code, article 1524)
# two passes: German, Austrian, Swiss and Liechtenstein addresses (quick, few files hold them), and German-language sites under every other ending
MODE = os.environ.get("MODE") or "home"; HOME_ = "url_host_tld in ('de', 'at', 'ch', 'li')"; PLACE = HOME_ if MODE == "home" else "url_host_tld = 'tr'" if MODE == "tr" else f"not ({HOME_}) and content_languages like '%deu%'"
for k, i in WORK:
    for t in range(8):
        try:
            R = c.execute("""select coalesce(url_host_private_domain, url_host_name), url_host_name, url from read_parquet(?) where fetch_status = 200 and regexp_matches(url_path, '""" + (PATH_TR if MODE == "tr" else r"(?i)(impress?um|imprint|offenlegung|anbieterkennzeichnung)[^/]{0,24}/?$") + """')
                              and """ + PLACE, [D + P[k][i]]).fetchall(); break
        except Exception as e: print("waiting", i, str(e)[-90:], flush=True); time.sleep(30 * (t + 1))
    else: st["files_not_read"] += 1; continue
    for d, h, u in R:
        st["pages"] += 1; o = B.get(d)
        if not o or k == o[2] and (len(u), u) < (len(o[1]), o[1]): B[d] = (h, u, k)
    st["files"] += 1; print("copy", k, "file", i, "pages", st["pages"], "websites", len(B), flush=True); time.sleep(1)
print("websites", len(B), dict(st), collections.Counter(d.rsplit(".", 1)[-1] for d in B).most_common(8), flush=True)
if TRIAL:
    if os.environ.get("LOCAL"): open(os.environ["LOCAL"], "w").write("\n".join(json.dumps([d, h, u]) for d, (h, u, _) in sorted(B.items())))
    sys.exit()
import store
if st["files_not_read"] > 3 * K: raise SystemExit("too many index files not read")
O = collections.defaultdict(list)
for d, (h, u, _) in B.items(): O[int(hashlib.sha1(d.encode()).hexdigest()[:8], 16) % 64].append(json.dumps([d, h, u]))
for k in range(64): store.put(f"src/names/{'trnotice' if MODE == 'tr' else 'imprint'}/urls/{k:02d}/{J + (0 if MODE == 'home' else 40):02d}.jl.gz", gzip.compress("\n".join(sorted(O[k])).encode()))
