"""One company's legal notice, read politely: robots.txt first, then the notice page (known address, or found through the link on the front page). Two or three requests a site, never more."""
import re, ssl, sys, time, urllib.parse, urllib.request, urllib.robotparser, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imprint_parse import parse
UA = "BuckinghamIntelligence/1.0 (+https://www.buckinghamcapitalconsulting.com; reads the legal notice only)"; LINK = re.compile(r"(?is)<a\b[^>]*href\s*=\s*[\"']?([^\"'\s>#]+)[^>]*>(.{0,200}?)</a>")
WANT = re.compile(r"(?i)impress?um|imprint|legal[ _-]?notice|offenlegung|anbieterkennzeichnung")
class Same(urllib.request.HTTPRedirectHandler): max_redirections = 5
OP = urllib.request.build_opener(Same())
def get(u, n=900_000, t=15):
    r = OP.open(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=.5", "Accept-Language": "de,en;q=.5"}), timeout=t); ct = r.headers.get("content-type") or ""
    if not re.search(r"html|text|xml", ct): return r.geturl(), ""
    b = r.read(n); m = re.search(r"charset=[\"']?([\w-]+)", ct) or re.search(rb"(?i)<meta[^>]+charset=[\"']?([\w-]+)", b[:4000]); c = m[1] if m else "utf-8"; c = c.decode() if isinstance(c, bytes) else c
    try: return r.geturl(), b.decode(c)
    except (UnicodeDecodeError, LookupError): return r.geturl(), b.decode("utf-8", "replace") if b.count(b"\xc3") > 2 else b.decode("cp1252", "replace")
def allowed(host):
    p = urllib.robotparser.RobotFileParser()
    try: _, s = get(f"https://{host}/robots.txt", 200_000, 10); p.parse(s.splitlines())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403): return lambda u: False
        p.parse([])
    except Exception: p.parse([])
    return lambda u: p.can_fetch("BuckinghamIntelligence", u)
def notice(host, url=None):
    """(address, what it states) or (None, why not)"""
    ok = allowed(host)
    try:
        if not url:
            home = f"https://{host}/"
            if not ok(home): return None, "robots"
            u, h = get(home); L = [urllib.parse.urljoin(u, a) for a, t in LINK.findall(h) if WANT.search(a) or WANT.search(re.sub(r"<[^>]+>", "", t))]; L = [a for a in L if a.startswith("http")]
            if not L: r = parse(h); return (u, r) if r else (None, "no link")
            url = min(L, key=len)
        if not ok(url): return None, "robots"
        u, h = get(url); r = parse(h); return (u, r) if r else (None, "no number")
    except urllib.error.HTTPError as e: return None, f"answer {e.code}"
    except Exception as e: return None, type(e).__name__
