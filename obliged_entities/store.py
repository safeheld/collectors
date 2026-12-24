"""Upload helper: writes to Buckingham storage using the GitHub Actions identity token (no stored secrets)."""
import json, os, time, urllib.request, urllib.parse, urllib.error
STORE = "https://r2load-frof.bcc-site-e3w.pages.dev"
_tok = [None, 0]
def token():
    if not _tok[0] or time.time() - _tok[1] > 240:
        u = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=buckingham-frof"
        r = urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
        _tok[0] = json.load(urllib.request.urlopen(r, timeout=30))["value"]; _tok[1] = time.time()
    return _tok[0]
def why(e, o):
    print("storage retry", o, type(e).__name__, getattr(e, "code", ""), (e.read()[:160] if hasattr(e, "read") else str(e)[:120]), flush=True)
SAVES, MOST = [0], int(os.environ.get("MAX_SAVES") or 5000)   # every file saved costs money: a job that would save more than this many stops itself
def put(o, data):
    SAVES[0] += 1
    if SAVES[0] > MOST: print(f"STOPPED: this job tried to save more than {MOST} files", flush=True); os._exit(3)
    for t in range(9):
        try:
            r = urllib.request.Request(f"{STORE}/gh/put?o={urllib.parse.quote(o)}", data=data, method="PUT",
                                       headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
            urllib.request.urlopen(r, timeout=300).read(); return
        except Exception as e: why(e, f"put {o} {len(data)} bytes"); time.sleep(5 * (t + 1))
    raise SystemExit("storage unavailable")
def get(o):
    for t in range(9):
        try:
            r = urllib.request.Request(f"{STORE}/gh/get?o={urllib.parse.quote(o)}", headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
            with urllib.request.urlopen(r, timeout=300) as x: return x.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            why(e, "get " + o); time.sleep(5 * (t + 1))
        except Exception as e: why(e, "get " + o); time.sleep(5 * (t + 1))
    raise SystemExit("storage unavailable")
def ls(prefix):
    out, c = [], None
    while True:
        q = f"{STORE}/gh/list?p={urllib.parse.quote(prefix)}" + (f"&c={urllib.parse.quote(c)}" if c else "")
        r = urllib.request.Request(q, headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
        j = json.load(urllib.request.urlopen(r, timeout=120)); out += j["keys"]; c = j["c"]
        if not c: return out
