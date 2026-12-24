"""Maldives, the public Business Registry (Ministry of Economic Development, business.egov.mv): owner of each sole trader, shareholders with the day they joined, directors with the day they were appointed.
Open to everybody without an account. Reads politely (GAP seconds between questions).
  python3 mv.py find NAME            what the register has under a name
  python3 mv.py list FILE OUT        reads each name in FILE, one JSON line per company to OUT
  python3 mv.py pages FROM TO OUT    reads the register page by page; can be stopped and run again"""
import html, json, os, re, subprocess, sys, time, datetime
B, UA, GAP, JAR = "https://business.egov.mv", "Buckingham-Intelligence/1.0 (hello@safeheld.com)", float(os.environ.get("GAP", "0.3")), "/tmp/mv.%d.jar" % os.getpid()
def ask(path, data=None):
    a = ["curl", "-sS", "--compressed", "--max-time", "45", "-b", JAR, "-c", JAR, "-A", UA, "-w", "\n%{http_code}"] + sum((["--data-urlencode", f"{k}={v}"] for k, v in (data or {}).items()), []) + [B + path]
    for t in range(6):
        r = subprocess.run(a, capture_output=True, text=True); b, _, c = r.stdout.rpartition("\n"); time.sleep(GAP)
        if c == "200": return b
        if c in ("403", "429"): time.sleep(40 * (t + 1))
        else: time.sleep(3 * (t + 1))
    raise SystemExit("the register does not answer; stopped")
txt = lambda h: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h or "")).split())
def rows(h):   # the entries of one page of results: address of the record, name, kind, number, status
    out = []
    for m in re.finditer(r'href="(/BusinessRegistry/ViewDetails/(\d+)\?key=-?\d+)"', h):
        if any(x["i"] == m[2] for x in out): continue
        out.append({"i": m[2], "u": m[1]})
    return out
def day(s):
    try: return datetime.datetime.strptime(s, "%d-%b-%Y").strftime("%Y-%m-%d")
    except ValueError: return None
def table(h, title):
    m = re.search(re.escape(title) + r"(?:(?!</table>).){0,3000}?<table.*?</table>", h, re.S | re.I)
    return [[txt(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", m[0], re.S)] if m else []
def details(u):
    h = ask(u); s = h[h.find("<main"):]; t = txt(re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S)); m = re.match(r"(.*?) \[ (.*?) \] (.*?) ?(?=SME Classification|Home Business|$)", t); r = {"i": re.search(r"/(\d+)\?", u)[1]}
    if m:
        q = re.search(r"\b((?:C|SP|P|CS|BN)-?\d{2,8}(?:/\d{4})?) ∙ ([A-Za-z ]+?)(?: (\d{4}[A-Z]{2}\w+))?$", m[3].strip()); r.update(n=m[1], k=m[2], adr=(m[3][:q.start()] if q else m[3]).strip(), no=q[1] if q else None, st=q[2] if q else None, upn=q[3] if q else None)
    o = re.search(r" Owner (.+?) (?:Business Names|Board of Directors|Shareholders|Managing Director) ", t); r["owner"] = o[1] if o and len(o[1]) < 160 else None; md = re.search(r"Managing Director (.+?) Board of Directors", t); r["md"] = md[1] if md and len(md[1]) < 120 else None; mp = re.search(r"Managing Partner (.+?) Partners ", t); r["mp"] = mp[1] if mp and len(mp[1]) < 120 else None
    r["dir"] = [[c[0], day(c[1]) if len(c) > 1 else None] for c in table(s, "Board of directors for") if c and c[0]]; r["sh"] = [[c[0], day(c[1]) if len(c) > 1 else None, *c[2:4]] for c in table(s, "Shareholders for") if c and c[0]]; r["par"] = [[c[0], day(c[1]) if len(c) > 1 else None] for c in table(s, "Partners for") if c and c[0]]
    return {k: v for k, v in r.items() if v not in (None, "", [])}
def search(q, page=1): return ask("/BusinessRegistry/SearchBusinessRegistry", {"query": q, "page": page})
if __name__ == "__main__":
    w = sys.argv[1]
    if w == "find":
        for x in rows(search(sys.argv[2]))[:6]: print(json.dumps(details(x["u"]), ensure_ascii=False))
    elif w == "list":
        with open(sys.argv[3], "a") as o:
            for l in open(sys.argv[2]):
                l = l.strip()
                for x in rows(search(l))[:4] if l else (): o.write(json.dumps({"asked": l, **details(x["u"])}, ensure_ascii=False) + "\n"); o.flush()
    else:
        a, b, f = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; done = {json.loads(l)["i"] for l in open(f)} if os.path.exists(f) else set()
        with open(f, "a") as o:
            for p in range(a, b + 1):
                for x in rows(search("", p)):
                    if x["i"] not in done: o.write(json.dumps({**details(x["u"]), "p": p}, ensure_ascii=False) + "\n"); done.add(x["i"])
                o.flush()
                if p % 50 == 0: print("page", p, "records", len(done), flush=True)
