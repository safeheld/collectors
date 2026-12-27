"""Before a one-person build is served: reads a sample of its records and counts any that still hold a personal tax number, birth date, e-mail, telephone or street address.
Prints counts only, never a name. Ends with an error if a personal detail is found that the serving step would not take out.
Usage: check_one.py [records per build, default 25000] [build ...]   (on a GitHub runner through store.py; BK_READ=live reads the live service's storage from our own machine)"""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import one
if os.environ.get("BK_READ") == "live":   # the read route our own test service uses; the key is read from its file and never shown
    import urllib.error, urllib.parse, urllib.request
    K = open(os.environ["BK_KEY_FILE"]).read().strip()
    def get(o):
        for t in range(4):
            try: return urllib.request.urlopen(urllib.request.Request("https://r2load-frof.bcc-site-e3w.pages.dev/get?" + urllib.parse.urlencode({"k": K, "o": "frof/" + o}), headers={"User-Agent": "curl/8.5.0"}), timeout=120).read()
            except urllib.error.HTTPError as e:
                if e.code == 404: return None
                err = e.code
            except Exception as e: err = type(e).__name__
        raise SystemExit(f"not readable: {o} {err}")
else:
    from core import store; get = store.get
A = [a for a in sys.argv[1:]]; WANT = int(A.pop(0)) if A and A[0].isdigit() else 25000
B = A or [f"br-one-v1-{i}" for i in range(4)] + ["au-one-v1", "ru-one-v1", "ua-one-v1", "cz-one-v1", "dk-one-v1", "sk-one-v1", "ro-one-v1", "coshops-v1", *(f"{c}-trader-v1" for c in ("ar", "pe", "ec", "do", "se", "co", "tw", "md", "de", "si")), "fr-full-v1", "us2-v1"]
IDS = {"BR-CNPJ": r"\d{8}", "AU-ABN": r"\d{11}", "FR-SIREN": r"\d{9}", "US-IA": r"\d{1,8}", "RU-OGRNIP": r"\d{15}", "UA-FOP": r"\d{1,9}", "CZ-ICO": r"\d{8}", "DK-CVR": r"\d{8}", "SK-ICO": r"\d{8}", "RO-ONRC": r"F\d{1,2}/\d+/\d{4}", "CO-MAT": r"\d{1,2}-\d+", "AR-CUIT": r"3[034]\d{9}", "TW-BAN": r"\d{8}", "MD-IDNO": r"1\d{12}", "DE-HR": r".{4,60}", "SI-MAT": r"\d{7}", "SI-TAX": r"\d{8}"}
FILES = 8   # the sample is spread over eight files, more where a build is small; a file is chosen by a scrambled number, so any stretch of it is a fair part of the build
bad = 0
for b in B:
    first = int(b[-1]) if b.startswith("br-one") else 0; step = 4 if b.startswith("br-one") else 1; shards = [i for i in range(256) if i % step == first]; shards = shards[::max(1, len(shards) // FILES)] + [i for i in shards if i not in shards[::max(1, len(shards) // FILES)]]
    st, solo, keys, after, wrong = collections.Counter(), 0, collections.Counter(), collections.Counter(), 0; n = 0; each = -(-WANT // FILES)
    for i in shards:
        if n >= WANT: break
        d = get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        if not d: print(b, "file missing", i); continue
        L = [x for x in gzip.decompress(d).decode().split("\n") if x]; s = max(1, len(L) // each)
        for line in L[::s][:each]:
            e = json.loads(line); n += 1; solo += bool(e.get("one_person")); keys.update(list(e))
            for k, v in e.items():
                if one.BADKEY.search(k): st["field " + k] += 1
            for x in e.get("ids") or []:
                p, _, v = str(x).partition(":"); wrong += not re.fullmatch(IDS.get(p, r"$^"), v)
            for k, v in e.items():
                if k in ("bid", "ids", "ev", "founded", "ended", "dissolved", "country", "kind", "status") or not isinstance(v, str): continue
                for x in one.private(v): st[f"{x} in {k}"] += 1
            if e.get("one_person"):
                g = one.guard(json.loads(line), after)
                if g and any(one.private(v) for k, v in g.items() if isinstance(v, str) and k not in ("bid", "founded", "ended", "dissolved")): bad += 1
    print(f"{b}: {n} records read, {solo} one-person. Fields: {' '.join(sorted(keys))}")
    print("   found:", dict(st) or "none", "| numbers in a wrong form:", wrong); print("   taken out when served:", dict(after) or "nothing", flush=True)
    if n < 20000: print("   NOTE: fewer than 20,000 read")
print("personal details that would still be served:", bad)
if bad: raise SystemExit(1)
