"""Shared helpers for reading an authority's own list page (standard library only; curl fetches). Every address is checked against the site's rules for machines first."""
import csv, gzip, html, io, json, os, re, subprocess, sys, time, urllib.parse, urllib.robotparser, zipfile, xml.etree.ElementTree as ET
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; OUT = os.environ.get("OUT", "out"); GAP = float(os.environ.get("GAP", "0.4")); _R = {}; _last = [0.0]
class Closed(Exception): pass
def _curl(u, extra=(), t=120):
    w = GAP - (time.time() - _last[0])
    if w > 0: time.sleep(w)
    _last[0] = time.time()
    r = subprocess.run(["curl", "-sS", "-L", "--compressed", "-m", str(t), "-A", UA, "-w", "\n%{http_code}", *extra, u], capture_output=True); b, _, c = r.stdout.rpartition(b"\n"); return b, c.decode("ascii", "replace")
def allowed(u):   # the site's own rules for machines, read once per host
    p = urllib.parse.urlsplit(u); h = f"{p.scheme}://{p.netloc}"
    if h not in _R:
        b, c = _curl(h + "/robots.txt", t=25); rp = None
        if c == "200" and b"<html" not in b[:400].lower(): rp = urllib.robotparser.RobotFileParser(); rp.parse(b.decode("utf8", "replace").splitlines())
        _R[h] = rp
    rp = _R[h]; return True if rp is None else rp.can_fetch("Buckingham-Intelligence", u) and rp.can_fetch(UA, u)
def get(u, post=None, headers=(), t=180, tries=3, text=False, enc="utf-8"):
    if not allowed(u): raise Closed(f"robots.txt forbids {u}")
    extra = [x for h in headers for x in ("-H", h)] + (["--data-raw", post] if post is not None else [])
    for k in range(tries):
        b, c = _curl(u, extra, t)
        if c == "200": return b.decode(enc, "replace") if text else b
        if c in ("401", "403", "404", "410", "451"): raise Closed(f"HTTP {c} {u}")
        time.sleep(6 * (k + 1))
    raise Closed(f"HTTP {c} {u}")
def T(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
def cells(table):
    out = []
    for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", table):
        cs = [T(c) for c in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)]
        if any(cs): out.append(cs)
    return out
H = re.compile(r"^(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+[a-z][a-z0-9-]{1,22}$")
def host(x):   # a web address as written by a regulator -> the bare host name, or None
    x = html.unescape(str(x or "")).strip().strip("\"'“”,;()[]<>").lower().replace("\u200b", "").replace("[.]", "."); x = re.sub(r"^[a-z]+:/{1,3}", "", x); h = x.partition("/")[0]; h = re.sub(r":\d+$", "", h.split("?")[0].split("#")[0]).strip(". "); h = re.sub(r"^www\d?\.", "", h)
    try: h = h.encode("idna").decode() if re.search(r"[^\x00-\x7f]", h) else h
    except UnicodeError: return None
    return h if H.match(h) and "@" not in x.partition("/")[0] else None
def hosts(text): return list(dict.fromkeys(h for h in (None if re.search(r'(?i)\.ltd/?$', m) and not re.match(r'(?i)https?:|www\.', m) else host(m) for m in re.findall(r"(?i)\b(?:https?://|www\.)[^\s,;<>\"')]+|\b[a-z0-9][a-z0-9.-]*\.(?:com|net|org|io|co|bet|casino|app|ai|eu|uk|de|fr|it|es|nl|se|dk|ch|at|be|pl|br|ca|au|nz|in|sg|hk|jp|cc|pro|biz|info|online|site|xyz|top|vip|club|live|finance|capital|trade|exchange|fund|markets|world|global|group|ltd|me|tv|ag|lv|ee|lt|cz|sk|hu|ro|bg|gr|pt|ie|fi|no|mt|cy|ph|za|ke|ng|mx|co\.[a-z]{2}|com\.[a-z]{2})\b(?:/[^\s,;<>\"')]*)?", text or "")) if h))
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
def xlsx(data, sheet=None):   # every sheet (or one, by position) of an Excel file as lists of text, no outside library
    z = zipfile.ZipFile(io.BytesIO(data)); ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(_NS + "si"): ss.append("".join(t.text or "" for t in si.iter(_NS + "t")))
    names = sorted((n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)), key=lambda n: int(re.search(r"\d+", n.rsplit("/", 1)[1])[0]))
    for i, n in enumerate(names):
        if sheet is not None and i != sheet: continue
        for row in ET.fromstring(z.read(n)).iter(_NS + "row"):
            out = []
            for c in row.iter(_NS + "c"):
                ref = c.get("r") or ""; col = 0
                for ch in re.match(r"[A-Z]*", ref)[0]: col = col * 26 + ord(ch) - 64
                v = c.find(_NS + "v"); tt = c.get("t"); val = ""
                if tt == "s" and v is not None: val = ss[int(v.text)]
                elif tt == "inlineStr": val = "".join(t.text or "" for t in c.iter(_NS + "t"))
                elif v is not None: val = v.text or ""
                while len(out) < (col or len(out) + 1) - 1: out.append("")
                out.append(val.strip())
            if any(out): yield out
def xl_day(v):   # an Excel day number -> 2026-12-26
    try: n = float(v)
    except (TypeError, ValueError): return (v or "")[:10]
    import datetime; return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(n))).isoformat() if 20000 < n < 80000 else str(v)
