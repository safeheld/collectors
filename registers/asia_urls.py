"""Websites of Japanese companies (.co.jp: one name for each registered company) and of Korean businesses (.kr): the addresses only, from the index of Common Crawl's newest open copies of the web (no page of it is read). The sites themselves are then read
one by one by asia_fetch.py. Output src/names/asia/urls/<jp or kr>/<part of 32>/<job>.jl.gz. Prints counts only. Usage: asia_urls.py <job> <jobs>"""
import collections, gzip, hashlib, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities"))
import duckdb, store
D = "https://data.commoncrawl.org/"; J, N = int(sys.argv[1]), int(sys.argv[2]); st = collections.Counter(); K = int(os.environ.get("CRAWLS") or 5)
def web(u):
    for t in range(8):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "BuckinghamIntelligence/1.0"}), timeout=90).read()
        except Exception as e: err = e; time.sleep(15 * (t + 1))
    raise SystemExit(f"{u}: {err}")
CS = [x.decode() for x in sorted(set(re.findall(rb"CC-MAIN-20\d\d-\d\d(?!\d)", web(D + "crawl-data/index.html"))), reverse=True)[:K]]; B = {"jp": {}, "kr": {}}
c = duckdb.connect(); c.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000; SET threads=2; SET enable_progress_bar=false")
for x in CS:
    P = [l for l in gzip.decompress(web(D + f"crawl-data/{x}/cc-index-table.paths.gz")).decode().split() if "subset=warc" in l]
    for i in range(J, len(P), N):
        for t in range(8):
            try:
                R = c.execute("""select url_host_tld, url_host_registered_domain, min_by(url_host_name, length(url)) from read_parquet(?) where url_host_tld in ('jp', 'kr') and fetch_status = 200
                                 and (url_host_tld = 'jp' and url_host_2nd_last_part = 'co' or url_host_tld = 'kr' and url_host_2nd_last_part not in ('or', 'go', 'ac', 're', 'pe', 'hs', 'ms', 'es', 'kg', 'sc', 'mil')) group by 1, 2""", [D + P[i]]).fetchall(); break
            except Exception as e: print("waiting", i, str(e)[-60:], flush=True); time.sleep(30 * (t + 1))
        else: st["files_not_read"] += 1; continue
        for t_, d, h in R: B[t_].setdefault(d, h)
        st["files"] += 1; time.sleep(.6)
    print(x, {k: len(v) for k, v in B.items()}, dict(st), flush=True)
if st["files_not_read"] > 6: raise SystemExit("too many index files not read")
for k, M in B.items():
    O = collections.defaultdict(list)
    for d, h in M.items(): O[int(hashlib.sha1(d.encode()).hexdigest()[:8], 16) % 32].append(json.dumps([d, h]))
    for q in range(32): store.put(f"src/names/asia/urls/{k}/{q:02d}/{J:02d}.jl.gz", gzip.compress("\n".join(sorted(O[q])).encode()))
