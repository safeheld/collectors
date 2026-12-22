"""Directors and secretaries of British companies, from the Companies House public data API, one call per company, within the published limit
of 600 calls in five minutes. Companies are read in order of use: regulated, trading abroad, supplying government, in court, filing accounts,
then every other live company. Kept: name, role, dates, birth month, nationality, country of residence, occupation. Never kept: addresses.
Prints counts only. Usage: uk_officers.py queue | uk_officers.py collect MINUTES"""
import base64, collections, gzip, json, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
ROOT = "src/ch-officers"; KEY = (os.environ.get("CH_API_KEY") or "").strip()
def queue():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "graph")); from core import NS
    num, live, score = {}, {}, collections.Counter()
    for i in range(NS):
        d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            m = re.search(r'"GB-CH:([A-Z0-9]{8})"', line)
            if m: b = re.search(r'"bid":\s?"(co_[0-9a-f]{16})"', line).group(1); num[b] = m.group(1); s = re.search(r'"status":\s?"([^"]*)"', line); live[b] = not s or "issol" not in s.group(1) and "onverted" not in s.group(1)
    print("numbers", len(num), "live", sum(live.values()), flush=True)
    W = {"licences-v1": 60, "uk-hmrc-v1": 40, "uk-trade-v1": 30, "contracts-v1": 30, "notices-v1": 15, "accounts-v1": 12, "resolve-lei-v1": 20, "listings-v1": 60, "news-v1": 60, "sanctions-v1": 80, "resolve-v1": 5, "co-trade-v1": 20}
    for w, p in W.items():
        got = set()
        for i in range(NS):
            d = store.get(f"src/graph/{w}/links/{i:03d}.jl.gz")
            if d: got |= set(re.findall(r'"(co_[0-9a-f]{16})"', gzip.decompress(d).decode()))
        got &= num.keys(); print(w, len(got), flush=True)
        for b in got: score[b] += p
    order = sorted((b for b in num if live[b]), key=lambda b: (-score[b], num[b][::-1])); store.put(f"{ROOT}/queue.txt.gz", gzip.compress("\n".join(num[b] for b in order).encode())); print("queue", len(order), "with intelligence", sum(1 for b in order if score[b]), flush=True)
def call(n, start=0):
    r = urllib.request.Request(f"https://api.company-information.service.gov.uk/company/{n}/officers?items_per_page=100&start_index={start}", headers={"Authorization": "Basic " + base64.b64encode((KEY + ":").encode()).decode(), "User-Agent": "Buckingham-Intelligence/1.0"})
    for a in range(8):
        try:
            with urllib.request.urlopen(r, timeout=40) as x: return json.load(x)
        except urllib.error.HTTPError as e:
            if e.code == 404: return {"items": []}
            if e.code in (401, 403): raise SystemExit(f"the register refused the key: {e.code}")
            time.sleep(60 if e.code == 429 else 5 * (a + 1))
        except Exception: time.sleep(5 * (a + 1))
    return None
def collect(minutes):
    if not KEY: raise SystemExit("no key in this repository")
    q = gzip.decompress(store.get(f"{ROOT}/queue.txt.gz")).decode().split("\n"); st = json.loads(store.get(f"{ROOT}/state.json") or b'{"next": 0, "part": 0}'); end = time.time() + 60 * minutes; out, C, t0, n0 = [], collections.Counter(), time.time(), st["next"]; print("start at", n0, "of", len(q), flush=True)
    def save():
        if not out: return
        store.put(f"{ROOT}/raw/{st['part']:06d}.jl.gz", gzip.compress("\n".join(out).encode())); st["part"] += 1; out.clear(); store.put(f"{ROOT}/state.json", json.dumps({**st, "queue": len(q), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
    k = 0; day = time.strftime("%Y-%m-%d")
    while time.time() < end and st["next"] < len(q):
        n = q[st["next"]]; L = []; start = 0
        while True:
            w = t0 + k * 0.503 - time.time()
            if w > 0: time.sleep(w)
            j = call(n, start); k += 1
            if j is None: C["failed"] += 1; break
            L += j.get("items") or []; start += 100
            if start >= min(j.get("total_results") or 0, 1000): break
        o = [[x.get("name"), x.get("officer_role"), x.get("appointed_on") or x.get("appointed_before"), x.get("resigned_on"), "{year}-{month:02d}".format(**x["date_of_birth"]) if (x.get("date_of_birth") or {}).get("year") and (x.get("date_of_birth") or {}).get("month") else None, x.get("nationality"), x.get("country_of_residence"), x.get("occupation"),
              ((((x.get("links") or {}).get("officer") or {}).get("appointments") or "").split("/") + ["", "", ""])[2] or None, (x.get("identification") or {}).get("registration_number"), (x.get("identification") or {}).get("place_registered")] for x in L]
        if j is not None: out.append(json.dumps([n, day, o], ensure_ascii=False, separators=(",", ":"))); C["companies"] += 1; C["officers"] += len(o)
        st["next"] += 1
        if len(out) >= 5000: save(); print(dict(C), "calls a second", round(k / (time.time() - t0), 2), flush=True)
    save(); print("done", dict(C), "next", st["next"], flush=True)
if __name__ == "__main__":
    if sys.argv[1] == "queue": queue()
    elif sys.argv[1] == "test": j = call("00445790"); print("key present", bool(KEY), "officers read", len((j or {}).get("items") or []), "fields", sorted((j or {}).get("items", [{}])[0]) if j else None)
    else: collect(int(sys.argv[2]))
