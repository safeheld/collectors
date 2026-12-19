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
def put(o, data):
    for t in range(5):
        try:
            r = urllib.request.Request(f"{STORE}/gh/put?o={urllib.parse.quote(o)}", data=data, method="PUT",
                                       headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
            urllib.request.urlopen(r, timeout=300).read(); return
        except Exception: time.sleep(3 * (t + 1))
    raise SystemExit("storage unavailable")
