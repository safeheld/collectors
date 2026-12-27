"""Where every job reads and saves. On our own server (BK_DATA is the data folder) that is a plain folder on its disk and nothing is charged for;
elsewhere it is Buckingham storage, reached with the GitHub Actions identity token (no stored secrets)."""
import json, os, re, shutil, sys, threading, time, urllib.request, urllib.parse, urllib.error, uuid
HOME = os.environ.get("BK_DATA")
STORE = os.environ.get("BK_SERVICE", "http://127.0.0.1:8080") if HOME else "https://r2load-frof.bcc-site-e3w.pages.dev"
_tok = [None, 0]
def token():
    if HOME: return os.environ["BK_JOB_KEY"]
    if not _tok[0] or time.time() - _tok[1] > 240:
        u = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=buckingham-frof"
        r = urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
        _tok[0] = json.load(urllib.request.urlopen(r, timeout=30))["value"]; _tok[1] = time.time()
    return _tok[0]
def why(e, o):
    print("storage retry", o, type(e).__name__, getattr(e, "code", ""), (e.read()[:160] if hasattr(e, "read") else str(e)[:120]), flush=True)
SAVES, MOST = [0], int(os.environ.get("MAX_SAVES") or 5000)   # every file saved costs money: a job that would save more than this many stops itself
def put(o, data):
    if HOME: return own_put(o, data)
    if len(data) > PART + 10_000_000 and isinstance(data, (bytes, bytearray)): return put_parts(o, data)
    SAVES[0] += 1
    if SAVES[0] > MOST: print(f"STOPPED: this job tried to save more than {MOST} files", flush=True); os._exit(3)
    for t in range(9):
        slip, no = next_save()
        try:
            r = urllib.request.Request(f"{STORE}/gh/put?o={urllib.parse.quote(o)}", data=data, method="PUT",
                                       headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0", "x-save-slip": slip, "x-save-number": str(no)})
            urllib.request.urlopen(r, timeout=300).read(); return
        except urllib.error.HTTPError as e:
            if e.code == 423:   # another day has begun, or saving has been switched off: the next slip tells which
                with _slip["lock"]: _slip["left"] = 0
                continue
            why(e, f"put {o} {len(data)} bytes"); time.sleep(5 * (t + 1))
        except Exception as e: why(e, f"put {o} {len(data)} bytes"); time.sleep(5 * (t + 1))
    raise SystemExit("storage unavailable")
PART = 60_000_000   # one call may carry 100 MB at most: a larger file goes up in parts and exists only when the last step has put them together
def put_parts(o, data):
    q = f"{STORE}/gh/put?o={urllib.parse.quote(o)}"
    def step(what, body, method):
        for t in range(9):
            SAVES[0] += 1
            if SAVES[0] > MOST: print(f"STOPPED: this job tried to save more than {MOST} files", flush=True); os._exit(3)
            slip, no = next_save()
            try:
                r = urllib.request.Request(q + what, data=body, method=method, headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0", "x-save-slip": slip, "x-save-number": str(no)})
                return urllib.request.urlopen(r, timeout=300).read()
            except urllib.error.HTTPError as e:
                if e.code == 423:
                    with _slip["lock"]: _slip["left"] = 0
                    continue
                why(e, f"put {o} {what[:8]} {len(body or b'')} bytes"); time.sleep(5 * (t + 1))
            except Exception as e: why(e, f"put {o} {what[:8]} {len(body or b'')} bytes"); time.sleep(5 * (t + 1))
        raise SystemExit("storage unavailable")
    i = "&id=" + urllib.parse.quote(json.loads(step("&mp=new", b"", "PUT"))["id"], safe=""); L = [json.loads(step(f"&mp={n + 1}{i}", bytes(data[a:a + PART]), "PUT")) for n, a in enumerate(range(0, len(data), PART))]
    step("&mp=end" + i, json.dumps(L).encode(), "PUT")
_slip = {"lock": threading.RLock(), "left": 0, "slip": "", "n": 0, "pid": 0}
def next_save():   # every attempt to save uses one number of a slip; a slip is asked for in small lots, so what is left over at the end is little
    with _slip["lock"]:
        if _slip["pid"] != os.getpid(): _slip.update(left=0, pid=os.getpid())   # a program started from this one never uses the same numbers
        if not _slip["left"]:
            n = 25 if SAVES[0] < 100 else 200
            for t in range(9):
                try:
                    j = json.loads(ask(f"/gh/slip?n={n}", "POST")); _slip.update(slip=j["slip"], n=j["n"], left=j["n"]); break
                except urllib.error.HTTPError as e:
                    if e.code == 423: print("STOPPED:", e.read().decode()[:200], flush=True); os._exit(4)
                    why(e, "slip"); time.sleep(3 * (t + 1))
                except Exception as e: why(e, "slip"); time.sleep(3 * (t + 1))
            else: raise SystemExit("storage unavailable")
        _slip["left"] -= 1; return _slip["slip"], _slip["n"] - _slip["left"]
def get(o):
    if HOME: return own_get(o)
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
    if HOME: return own_ls(prefix)
    out, c = [], None
    while True:
        q = f"{STORE}/gh/list?p={urllib.parse.quote(prefix)}" + (f"&c={urllib.parse.quote(c)}" if c else "")
        r = urllib.request.Request(q, headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
        j = json.load(urllib.request.urlopen(r, timeout=120)); out += j["keys"]; c = j["c"]
        if not c: return out
def stored(prefix):   # the newest day a file under this address was stored: the day its source was really read, for records that carry no day of their own
    if HOME: root = f"{HOME}/frof"; L = [time.strftime("%Y-%m-%d", time.gmtime(os.path.getmtime(f"{root}/{k}"))) for k, _ in own_ls(prefix)]; return max(L, default=None)
    L, c = [], None
    while True:
        r = urllib.request.Request(f"{STORE}/gh/list?d=1&p={urllib.parse.quote(prefix)}" + (f"&c={urllib.parse.quote(c)}" if c else ""), headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
        j = json.load(urllib.request.urlopen(r, timeout=120)); L += [k[2] for k in j["keys"] if len(k) > 2]; c = j["c"]
        if not c: return max(L, default=None)
def ask(path, method="GET", timeout=120):   # a question to the running service, as one of its own jobs
    r = urllib.request.Request(STORE + path, method=method, headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
    with urllib.request.urlopen(r, timeout=timeout) as x: return x.read()
def drop(ver):   # removes a version of the serving files that is neither live nor the one before it
    assert re.fullmatch(r"\d{6,20}", ver); n = 0
    if HOME:
        p = json.loads(own_get("src/serve/pack.json") or b"{}"); assert p.get("ver") and ver not in (p["ver"], p.get("prev")); d = f"{HOME}/frof/src/serve/pack/{ver}"
        n = sum(len(f) for _, _, f in os.walk(d)); shutil.rmtree(d, ignore_errors=True); return n
    while True:
        r = json.loads(ask(f"/gh/drop?v={ver}", "POST", 300)); n += r["removed"]
        if not r["more"]: return n
# ---- our own disk: one key is one file. A file is written beside its place and moved in whole, so nobody ever reads half a file
FREE = float(os.environ.get("BK_MIN_FREE_GB") or 20) * 1e9; _free = [0]
def own_path(o):
    if not re.fullmatch(r"(raw|st|oe|src)/[A-Za-z0-9._/-]{1,160}", o) or any(x in ("", ".", "..") for x in o.split("/")): raise ValueError("not a key: " + o)
    return f"{HOME}/frof/{o}"
def own_put(o, data):
    p = own_path(o); SAVES[0] += 1
    if time.time() - _free[0] > 5:
        if shutil.disk_usage(HOME).free < FREE: print("STOPPED: the disk is nearly full, nothing more is saved", flush=True); os._exit(4)
        _free[0] = time.time()
    os.makedirs(f"{HOME}/.tmp", exist_ok=True); t = f"{HOME}/.tmp/{uuid.uuid4().hex}"
    try:
        with open(t, "wb") as f:
            if hasattr(data, "read"): shutil.copyfileobj(data, f, 1 << 20)
            else: f.write(data.encode() if isinstance(data, str) else data)
        os.makedirs(os.path.dirname(p), exist_ok=True); os.replace(t, p)
    finally:
        if os.path.exists(t): os.remove(t)
    try: os.remove(f"{HOME}/.meta/frof/{o}.json")
    except FileNotFoundError: pass
def own_get(o):
    at = own_piece(o)
    if at: return own_part(*at)
    try:
        with open(own_path(o), "rb") as f: return f.read()
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError): return None
def own_ls(prefix):
    root = f"{HOME}/frof"; out = []; d = prefix.rpartition("/")[0]; assert ".." not in prefix.split("/")
    for a, _, fs in os.walk(os.path.join(root, d)):
        for f in fs:
            k = os.path.relpath(os.path.join(a, f), root)
            if k.startswith(prefix): out.append([k, os.path.getsize(os.path.join(a, f))])
    return sorted(out)
def own_piece(o):   # the same small pieces the service reads: they live in packs (graph/pack.py), under the version that is live
    ptr = lambda f: json.loads(own_get(f) or b"{}")
    m = re.fullmatch(r"src/serve/(entities4|links4|cards)/([0-9a-f]{2})([0-9a-f]{2})\.(?:jl\.)?gz", o)
    if m: at, key = f"{m[1]}/{m[2]}", m[3]
    elif m := re.fullmatch(r"src/serve/ids/([0-9a-f])([0-9a-f]{2})\.(\d)\.gz", o): at, key = f"ids.{m[3]}/{m[1]}", m[1] + m[2]
    elif m := re.fullmatch(r"src/serve/(names3p?)/(.+)\.(\d)\.jl\.gz", o): at, key = f"names.{m[3]}/{_pk().slot(m[2][:3]):02x}", f"{m[1]}/{m[2]}"
    elif m := re.fullmatch(r"src/chain/flow/([a-z]+)/([0-9a-f]{2})([0-9a-f]{2})\.jl\.gz", o):
        v = ptr("src/chain/flowp.json").get(m[1]); return (f"src/chain/flowp/{m[1]}/{v}/{m[2]}", m[3]) if v else None
    else: return None
    v = ptr("src/serve/pack.json").get("ver"); return (f"src/serve/pack/{v}/{at}", key) if v else None
def _pk():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); import pack; return pack
def own_part(o, key):   # one piece of a pack: its list at the front, then only that piece
    import struct
    try: f = open(own_path(o), "rb")
    except FileNotFoundError: return None
    with f:
        h = f.read(8); assert h[:4] == b"BPK1", "not a pack: " + o; n = struct.unpack("<I", h[4:])[0]; m = _pk().mark(key); lo, hi = 0, n
        while lo < hi:
            c = (lo + hi) // 2; f.seek(8 + 16 * c); a, z, at, ln = struct.unpack("<IIII", f.read(16)); v = a << 32 | z
            if v == m: f.seek(8 + 16 * n + at); return f.read(ln)
            if v < m: lo = c + 1
            else: hi = c
    return None
