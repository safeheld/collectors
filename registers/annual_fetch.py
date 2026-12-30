"""One polite download of a company's yearly report from the company's own website: robots.txt first (a refusal is final), one file at a time, at most 60 MB; the file is read and thrown away, only the list of companies it owns is kept."""
import os, re, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import annual_list
UA = "BuckinghamIntelligence/1.0 (+https://www.buckinghamcapitalconsulting.com; reads published yearly reports)"; R = {}
def raw(u, n, t): return urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(u, safe="%/:=&?~#+!$,;'@()*[]"), headers={"User-Agent": UA, "Accept": "*/*"}), timeout=t).read(n)
def allowed(u):
    h = urllib.parse.urlsplit(u); k = f"{h.scheme}://{h.netloc}"
    if k not in R:
        p = urllib.robotparser.RobotFileParser(); R[k] = p
        try: p.parse(raw(k + "/robots.txt", 300_000, 15).decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e: p.parse(["User-agent: *", "Disallow: /"] if e.code in (401, 403, 429) else [])
        except Exception: p.parse(["User-agent: *", "Disallow: /"])   # no answer: left alone
    return R[k].can_fetch("BuckinghamIntelligence", u)
def report(u):
    """(why not or None, names, rows)"""
    if not allowed(u): return "closed by robots.txt", [], []
    try: b = raw(u, 60_000_001, 60)
    except urllib.error.HTTPError as e: return f"answer {e.code}", [], []
    except Exception as e: return type(e).__name__, [], []
    if len(b) > 60_000_000 or b[:1024].find(b"%PDF") < 0: return "not a PDF of usual size", [], []
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b); f.flush(); N, L = annual_list.rows(f.name)
    return None, N, L
def year(u, default=None):
    y = [int(x) for x in re.findall(r"(?<!\d)20[12]\d(?!\d)", u) if int(x) <= time.gmtime().tm_year]; return max(y) if y else default
