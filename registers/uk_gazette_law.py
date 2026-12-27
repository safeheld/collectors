"""Every company the Registrar for England and Wales named in his weekly list since 2009, closed ones included: the Company Law Official Notifications supplement to The London Gazette (Open Government Licence v3.0).
One file a week: company number, name, kind of document, day. Kept: the text of each weekly list and, beside it, one line a company (number, name, first and last day, kinds of document).
The Gazette's fair use rules are kept to the letter (https://www.thegazette.co.uk/fair-use-policy and its robots file): only between 21:00 and 07:00 UK time, one request at a time with at least ten seconds between two, our name and address in every request,
and a pause as long as it asks for. Prints counts only.   Usage: uk_gazette_law.py [most issues tonight] [Edinburgh | Belfast]
Scotland and Northern Ireland have lists of their own (The Edinburgh and The Belfast Gazette), numbered among those papers' other issues: the list is the issue whose first page says so."""
import collections, datetime, gzip, json, os, subprocess, sys, time, zoneinfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from chunks import store
import gazparse
UA = "Buckingham-Register-Reader/1.0 (https://www.buckinghamcapitalconsulting.com/data)"
LDN = zoneinfo.ZoneInfo("Europe/London"); P = "src/uk-gaz/"; MOST = int(sys.argv[1]) if len(sys.argv) > 1 else 2000; CITY = sys.argv[2] if len(sys.argv) > 2 else "London"; last = 0.0; P += "" if CITY == "London" else CITY.lower() + "/"
def night():   # ten minutes' margin at each end
    t = datetime.datetime.now(LDN); m = t.hour * 60 + t.minute; return m >= 21 * 60 or m < 6 * 60 + 50
def full(t): s = "9780116" + t; return t + str((10 - sum(int(x) * (3 if i % 2 else 1) for i, x in enumerate(s)) % 10) % 10)   # the issue number is the end of the list's own ISBN: five digits and the check digit
def get(url, to):
    global last
    for k in range(4):
        time.sleep(max(0, 11 - (time.time() - last)))
        if not night(): return "day"
        r = subprocess.run(["curl", "-sS", "-L", "--max-time", "600", "-A", UA, "-D", "/tmp/h", "-o", to, "-w", "%{http_code}", url], capture_output=True, text=True); last = time.time(); c = r.stdout.strip()[-3:]
        if c in ("429", "503"):
            h = open("/tmp/h", errors="ignore").read().lower(); w = next((l.split(":", 1)[1].strip() for l in h.split("\n") if l.startswith("retry-after")), ""); w = int(w) if w.isdigit() else 300; print("asked to wait", w, "seconds", flush=True)
            if w > 3600: return "wait"
            time.sleep(w); continue
        return c
    return c
have = {k.split("/")[-1].split(".")[0] for k, _ in store.ls(P + "week/")}; print("weeks held", len(have), flush=True)
now = datetime.datetime.now(LDN).date(); newest = 90126 + max(0, (now - datetime.date(2026, 12, 22)).days // 7)   # 90126 was 22 December 2026, one number a week
line = [str(n) for n in range(newest, 90000, -1)] + [str(n) for n in range(82999, 81400, -1)]; st = collections.Counter(); missed = 0; seen = set()
def weeks():   # the issue numbers to read, newest first
    if CITY == "London": yield from ((t, f"https://www.thegazette.co.uk/London/issue/{full(t)}/data.pdf") for t in line if t not in have); return
    n, step = {"Edinburgh": (29364, 3), "Belfast": (8951, 2)}[CITY]; n += step * max(0, (now - datetime.date(2026, 12, 22)).days // 7); first = {"Edinburgh": 26500, "Belfast": 7050}[CITY]; lost = 0
    known = sorted(map(int, have), reverse=True)
    while n > first and lost < 6:
        hit = next((x for x in known if abs(x - n) < step), None)
        for x in [hit] if hit else [n, n - 1, n + 1, n - 2, n + 2][:5 if step == 3 else 3]:
            if hit or get(f"https://www.thegazette.co.uk/{CITY}/issue/{x}/supplement/1/data.pdf", "/tmp/c.pdf") == "200" and "OFFICIAL NOTIFICATIONS" in subprocess.run(["pdftotext", "-layout", "/tmp/c.pdf", "-"], capture_output=True, text=True).stdout:
                if not hit: yield str(x), f"https://www.thegazette.co.uk/{CITY}/issue/{x}/data.pdf"
                n = x - step; lost = 0; break
        else: lost += 1; n -= step; st["weeks not found"] += 1
        if not night(): return
for t, url in weeks():
    if t in have or st["read"] >= MOST: continue
    if not night(): print("daytime: stopped, the rest another night"); break
    c = get(url, "/tmp/i.pdf")
    if c in ("day", "wait"): print("stopped:", c); break
    head = open("/tmp/i.pdf", "rb").read(5) if c == "200" else b""
    if head != b"%PDF-":
        st["no such week"] += 1; missed += 1; print(t, "answer", c, flush=True)
        if missed >= 12: print("twelve in a row without an answer: stopped"); break
        continue
    missed = 0; subprocess.run(["pdftotext", "-layout", "/tmp/i.pdf", "/tmp/i.txt"], check=True); x = open("/tmp/i.txt", errors="replace").read(); C = {}; n = 0
    for name, num, kind, day in gazparse.rows(x):
        n += 1; d = f"{day[6:]}-{day[3:5]}-{day[:2]}"; o = C.get(num)
        if o is None: C[num] = o = {"n": num, "name": name, "a": d, "b": d, "k": {}}
        o["a"] = min(o["a"], d); o["b"] = max(o["b"], d); o["k"][kind or "?"] = d
        if kind == "A2" and "/" in name: o["ch"] = name
        elif "/" not in name or "/" in o["name"]: o["name"] = name
    if n < (2000 if CITY == "London" else 100): st["weeks with too little to read"] += 1; print(t, "only", n, "lines read of", len(x), "characters", flush=True)
    store.put(P + f"text/{t}.txt.gz", gzip.compress(x.encode(), 6))
    if n >= (2000 if CITY == "London" else 100): store.put(P + f"week/{t}.jl.gz", gzip.compress(("\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in C.values()) + "\n").encode()))
    st["read"] += 1; st["lines"] += n; seen.update(C)
    if st["read"] % 10 == 1: print(t, "companies this week", len(C), "| so far", dict(st), "different companies", len(seen), flush=True)
print("DONE", dict(st), "different companies", len(seen))
