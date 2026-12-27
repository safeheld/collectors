"""leaders_batch: runs leaders.py over a long list of company sites, on any number of machines at once.
  python3 leaders_batch.py firms.jsonl found.jsonl --part 3/20 --threads 32
firms.jsonl, one firm a line: {"id": "...", "name": "Acme Ltd", "country": "GB", "site": "acme.co.uk", "number": "01234567", "town": "Leeds", "names": [], "official": null}
  id, name, country and site are needed; number and town raise the share that can be proven; "official" is set to "the regulator's record" only where a regulator's own register gives the address.
--part k/n: machine k of n. The list is split by site, so one site is only ever read by one machine, and two firms on one site are read one after the other: a page a second per site holds however many machines run.
found.jsonl, one line a firm: {"id", "site", "status", "proven", "proof", "people": [{"name", "role", "words", "page", "how"}], "read_on"}. Load only where "proven" is true.
Started again with the same output file it goes on where it stopped. A site that refused (robots.txt, 401, 403, 429 or a human check) is written down as refused and is not asked again. Needs curl, leaders.py, firstnames.txt and commonwords.txt in one folder; no key, no library.
The log shows counts only."""
import argparse, collections, concurrent.futures as cf, datetime, hashlib, json, os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import leaders as L
def host(s): return L.base(s.strip().lower().split("://")[-1].split("/")[0].split(":")[0])
def main():
    a = argparse.ArgumentParser(); a.add_argument("firms"); a.add_argument("found"); a.add_argument("--part", default="1/1"); a.add_argument("--threads", type=int, default=32); a.add_argument("--minutes", type=float, default=0, help="stop cleanly after so many minutes"); o = a.parse_args(); k, n = map(int, o.part.split("/")); t0 = time.time(); done = set()
    if os.path.exists(o.found):
        for l in open(o.found, encoding="utf-8"):
            try: done.add(json.loads(l)["id"])
            except ValueError: pass
    G = collections.defaultdict(list)
    for l in open(o.firms, encoding="utf-8"):
        if l.strip():
            r = json.loads(l); h = host(r.get("site") or "")
            if "." in h and r["id"] not in done and int(hashlib.sha1(h.encode()).hexdigest(), 16) % n == k - 1: G[h].append(r)
    out = open(o.found, "a", encoding="utf-8"); lock = threading.Lock(); C = collections.Counter(); total = sum(map(len, G.values())); print(f"part {k}/{n}: {total} firms on {len(G)} sites, {len(done)} done before", flush=True)
    def site(h):
        refused = False
        for r in G[h]:
            if o.minutes and time.time() - t0 > o.minutes * 60: return
            if refused: x = {"status": "robots.txt or the site refuses programs", "people": [], "proven": False, "proof": ""}
            else:
                try: x = L.leaders(r["name"], r.get("country") or "", r["site"], r.get("number"), r.get("town"), r.get("names") or (), r.get("official"))
                except Exception as e: x = {"status": f"fault {type(e).__name__}", "people": [], "proven": False, "proof": ""}
            refused = "refuses" in str(x.get("status")); P = [{q: g[q] for q in ("name", "role", "words", "page", "how")} for g in x["people"]]
            with lock:
                out.write(json.dumps({"id": r["id"], "site": x.get("site") or h, "status": x["status"], "proven": bool(x.get("proven")), "proof": x.get("proof") or "", "people": P, "read_on": datetime.date.today().isoformat()}, ensure_ascii=False) + "\n"); out.flush()
                C["firms"] += 1; C["read"] += x["status"] == "read"; C["refused"] += refused; C["proven"] += bool(x.get("proven")); C["named"] += bool(x.get("proven") and P); C["people"] += len(P) if x.get("proven") else 0; C["faults"] += str(x["status"]).startswith("fault")
                if C["firms"] % 200 == 0: print(dict(C), f"{C['firms'] / (time.time() - t0) * 3600:.0f} an hour", flush=True)
            r.clear()
    with cf.ThreadPoolExecutor(o.threads) as X: list(X.map(site, list(G)))
    print("end", dict(C), f"{C['firms'] / max(1, time.time() - t0) * 3600:.0f} an hour", flush=True)
if __name__ == "__main__": main()
