"""India's list of small and medium businesses (Udyam), read from the Open Government Data Platform's own interface with the owner's free key (secret DATA_GOV_IN_KEY; it never stands in a log).
Resource "List of MSME Registered Units under UDYAM", Ministry of Micro, Small and Medium Enterprises, Government Open Data License India. Ten thousand lines a call, one state at a time, three calls at once, a rest where the service asks for one. Can be stopped and started: pieces already kept are not read again.
Kept from each line: name, state, district, post code, day, trades. The street address is dropped before anything is saved. Prints counts only.   Usage: udyam.py states | read <first letter group 0..3>"""
import gzip, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
R = "8b68ae56-84cf-4728-a0a6-1be11028dea7"; KEY = os.environ.get("DATA_GOV_IN_KEY") or ""; ROOT = "src/reg/udyam/"
if not re.fullmatch(r"[0-9A-Za-z]{20,80}", KEY): raise SystemExit("no key in the secret DATA_GOV_IN_KEY")
def ask(off, n, state=None):
    q = {"api-key": KEY, "format": "json", "offset": off, "limit": n, **({"filters[State]": state} if state else {})}; wait = 5
    for t in range(12):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.data.gov.in/resource/{R}?" + urllib.parse.urlencode(q), headers={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0", "Accept": "application/json"}), timeout=300).read())
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404): raise SystemExit(f"the service refuses the question ({e.code}): stopped")
            wait = max(wait, 30) if e.code == 429 else wait; w = f"HTTP {e.code}"
        except Exception as e: w = type(e).__name__
        print("again after", wait, "seconds:", w, flush=True); time.sleep(wait); wait = min(300, wait * 2)
    raise SystemExit("no answer: stopped, what was read is kept")
STATES = """ANDAMAN AND NICOBAR ISLANDS|ANDHRA PRADESH|ARUNACHAL PRADESH|ASSAM|BIHAR|CHANDIGARH|CHHATTISGARH|DELHI|GOA|GUJARAT|HARYANA|HIMACHAL PRADESH|JAMMU AND KASHMIR|JHARKHAND|KARNATAKA|KERALA|LADAKH|LAKSHADWEEP|MADHYA PRADESH|MAHARASHTRA|MANIPUR|MEGHALAYA|MIZORAM|NAGALAND|ODISHA|PUDUCHERRY|PUNJAB|RAJASTHAN|SIKKIM|TAMIL NADU|TELANGANA|THE DADRA AND NAGAR HAVELI AND DAMAN AND DIU|TRIPURA|UTTAR PRADESH|UTTARAKHAND|WEST BENGAL""".split("|")
def states():
    whole = int(ask(0, 1).get("total") or 0); n = {s: int(ask(0, 1, s).get("total") or 0) for s in STATES}; print("whole list", whole, "by state", sum(n.values()), n, flush=True)
    names = {s for s, k in n.items() if not k}
    if names: print("states that answer nothing under this spelling:", len(names))
    store.put(ROOT + "states.json", json.dumps({"whole": whole, "states": n, "as_of": time.strftime("%Y-%m-%d")}).encode())
def read(g):
    N = json.loads(store.get(ROOT + "states.json")); have = {k for k, _ in store.ls(ROOT)}; todo = [(s, off) for s, n in sorted(N["states"].items()) for off in range(0, n, 10000)][g::4]; todo = [(s, o) for s, o in todo if f"{ROOT}{s.replace(' ', '_')}-{o:09d}.jl.gz" not in have]; print("pieces to read", len(todo), flush=True)
    end = time.time() + 5.3 * 3600; st = {"lines": 0, "pieces": 0, "short": 0}
    def one(t):
        if time.time() > end: return
        s, o = t; L = ask(o, 10000, s).get("records") or []; low = lambda r: {re.sub(r"[^a-z]", "", k.lower()): v for k, v in r.items()}; out = []
        for r in map(low, L): out.append(json.dumps([r.get("enterprisename"), r.get("state"), r.get("district"), r.get("pincode"), r.get("registrationdate"), r.get("activities")], ensure_ascii=False))
        if not out: st["short"] += 1; return
        store.put(f"{ROOT}{s.replace(' ', '_')}-{o:09d}.jl.gz", gzip.compress("\n".join(out).encode())); st["lines"] += len(out); st["pieces"] += 1; st["short"] += len(out) < 10000
        if st["pieces"] % 50 == 0: print(dict(st), flush=True)
    with ThreadPoolExecutor(3) as ex: list(ex.map(one, todo))
    print("done", dict(st), "left", len(todo) - st["pieces"], flush=True)
states() if sys.argv[1] == "states" else read(int(sys.argv[2]))
