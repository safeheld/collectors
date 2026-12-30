"""Who owns India's trade marks: the weekly Trade Marks Journal of the Controller General of Patents, Designs and Trade Marks (issues since January 2014, no account). Its copyright policy lets anyone reproduce it free in any format with the source named: https://ipindia.gov.in/copyright-policy
Kept for each mark: its number, the issue's day, the owner's name when it is a firm's or a trade name, the kind of owner, the country, the post code. Left out: an owner who is only a person, and every street address. One file at a time with a pause; stops for good if the site refuses.
Output src/reg/intm/<issue>.jl.gz, goes on where it stopped, newest issue first. Prints counts only.   Usage: in_tm.py [test]"""
import sys, os, re, subprocess, collections, gzip, json, time, urllib.request, urllib.parse, urllib.error
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")]
from in_tm_firm import firm, norm
import store, socket; socket.setdefaulttimeout(300)
BASE = "https://search.ipindia.gov.in"; UA = "Buckingham register reader (harry@buckinghamcapitalconsulting.co.uk)"; T0 = time.time(); LIMIT = 19200
LANDS = "CHINA|HONG KONG|TAIWAN|JAPAN|KOREA|USA|U S A|UNITED STATES|UNITED STATES OF AMERICA|UNITED KINGDOM|ENGLAND|GERMANY|FRANCE|ITALY|SPAIN|SWITZERLAND|NETHERLANDS|SINGAPORE|MALAYSIA|THAILAND|INDONESIA|VIETNAM|UAE|UNITED ARAB EMIRATES|DUBAI|SRI LANKA|BANGLADESH|NEPAL|PAKISTAN|CANADA|AUSTRALIA|SWEDEN|DENMARK|IRELAND|TURKEY|ISRAEL|CAYMAN ISLANDS|BRITISH VIRGIN ISLANDS|LUXEMBOURG|BELGIUM|AUSTRIA|RUSSIA|BRAZIL|SAUDI ARABIA|MAURITIUS"
LR = re.compile(r"\b(%s)\b[ \d]*$" % LANDS)
CORP = re.compile(r"BODY INCORP|COMPANY|LIMITED|LLP|LIABILITY|INCORPORATED|CORPORATION|PVT", re.I); GROUP = re.compile(r"PARTNERSHIP|TRUST|SOCIETY|HINDU|HUF|ASSOCIATION|STATUTORY|GOVERN", re.I)
TRADE = re.compile(r"\b(TRADING AS|TRADE AS|TRADING IN THE NAME|PROPRIETOR|PROPRIETRIX|PROP|SOLE PROP\w*|DOING BUSINESS AS|DBA|M S|MESSRS)\b")
def table(p):
    m = re.search(r"Type of Applicant\s+(.+)", p)
    if not m: return None
    a = p.find("Application Details"); b = p.find("Proprietor/Applicant Address"); q = p[a:b] if 0 <= a < b else ""
    L = q.split("\n")[1:]; cut = next((i for i, l in enumerate(L) if "Proprietor/Applicant" in l), 0)
    end = next((i for i in range(cut + 1, len(L)) if L[i].strip() and re.search(r"[\u0900-\u097f].{0,40}/\s{2,}", L[i])), len(L))
    nm = " ".join(re.split(r"Proprietor/Applicant\s*", l)[-1].strip() for l in L[:end] if l.strip())
    c = p[b:m.start()]; ad = " ".join(re.split(r"/\s{2,}|Proprietor/Applicant Address", l)[-1].strip() for l in (L[end:] + c.split("\n")))
    return nm, m.group(1).strip(), re.sub(r"[^\x00-\x7f]+", " ", ad)
def text(p):
    m = re.search(r"(?m)^\s*(\d{6,8})\s+(\d\d/\d\d/\d{4})\s*$", p); a = re.search(r"Address for service|Used Since|Proposed to be Used", p)
    if not m or not a or a.start() < m.end(): return None
    L = [l.strip() for l in p[m.end():a.start()].split("\n") if l.strip()]
    L = [l for l in L if not re.match(r"Priority claimed|\d{6,8}\s", l)]
    if not L: return None
    nm = L[0]; nm += " " + L[1] if len(L) > 1 and re.match(r"(?i)trading as", L[1]) else ""
    ty = L[-1] if len(L) > 1 else ""; ad = " ".join(L[1:])
    return nm, ty, ad
def get(url, data=None):
    return urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"User-Agent": UA}))
def issues():   # the journal's own list of issues and files
    p = get(BASE + "/IPOJournal/Journal/Trademark").read().decode("utf8", "replace"); I = collections.defaultdict(list); D = {}
    for r in re.split(r"<tr", p)[1:]:
        F = [f.replace("&amp;", "&") for f in re.findall(r'(?i)name="FileName"[^>]*value="([^"]+\.pdf)"|value="([^"]+\.pdf)"[^>]*name="FileName"', r) for f in f if f]
        d = re.search(r"\b(\d\d)/(\d\d)/(\d{4})\b", r)
        for f in F:
            m = re.search(r"TMR[\\/]\d{4}[\\/]([^\\/]+)[\\/]", f) or re.search(r"[\\/](\d{3,5})[\\/]", f)
            if m: I[m[1]].append(f); D[m[1]] = f"{d[3]}-{d[2]}-{d[1]}" if d else None
    return I, D
def read(pdf, day, st):
    t = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, timeout=1500).stdout.decode("utf8", "replace").split("\f"); out = []
    for p in t:
        if not ("Type of Applicant" in p or re.search(r"(?m)^\s*\d{6,8}\s+\d\d/\d\d/\d{4}\s*$", p)): continue
        r = table(p) or text(p)
        if not r or len(r[0]) < 2: st["marks not read"] += 1; continue
        nm, ty, ad = r; st["marks read"] += 1; u = norm(nm); land = LR.search(norm(ad)); land = land.group(1) if land else "INDIA"
        if CORP.search(ty) and "PARTNERSHIP FIRM" not in ty.upper() or re.search(r"\b(LTD|LIMITED|LLP|INC|LLC|CORP|CORPORATION|GMBH)\b", u): g = "company"
        elif GROUP.search(ty) or re.search(r"\b(PARTNERS|PARTNERSHIP|TRUST|SOCIETY)\b", u): g = "group"
        elif TRADE.search(u) or firm(nm): g = "sole"
        else: st["a person with no trade name, left out"] += 1; continue
        n = re.search(r"(?m)^\s*(\d{6,8})\s+\d\d/\d\d/\d{4}\s*$", p) or re.search(r"(?<!\d)(\d{7,8})(?!\d)", p); z = re.findall(r"(?<!\d)([1-9]\d{5})(?!\d)", ad) if land == "INDIA" else []
        out.append([" ".join(nm.split())[:200], g, land, z[-1] if z else None, n[1] if n else None, day]); st[g] += 1
    return out
if __name__ == "__main__":
    TEST = "test" in sys.argv; st = collections.Counter(); I, D = issues(); print("issues", len(I), "files", sum(map(len, I.values())), flush=True)
    if len(I) < 500: raise SystemExit("the list of issues is not whole: nothing read")
    have = {k.split("/")[-1][:-6] for k, _ in store.ls("src/reg/intm/")}; todo = sorted((i for i in I if i not in have), key=lambda i: D[i] or "", reverse=True); print("held", len(have), "to read", len(todo), flush=True)
    for i in todo[:1] if TEST else todo:
        if time.time() - T0 > LIMIT: break
        rows = []; bad = 0
        for f in I[i][:1] if TEST else I[i]:
            try:
                with get(BASE + "/IPOJournal/Journal/ViewJournal", urllib.parse.urlencode({"FileName": f}).encode()) as r, open("/tmp/j.pdf", "wb") as w:
                    while b := r.read(1 << 20): w.write(b)
                if open("/tmp/j.pdf", "rb").read(4) != b"%PDF": st["not a PDF"] += 1; bad += 1; continue
                st["megabytes"] += os.path.getsize("/tmp/j.pdf") >> 20; rows += read("/tmp/j.pdf", D[i], st); st["files"] += 1
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429): print("the site refuses", e.code, dict(st)); raise SystemExit(1)
                st[f"answer {e.code}"] += 1; bad += 1
            except Exception as e: st[type(e).__name__] += 1; bad += 1
            time.sleep(1.5)
        if TEST: print(len(rows), dict(st)); break
        if bad < len(I[i]) and rows: store.put(f"src/reg/intm/{i}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in rows).encode())); st["issues saved"] += 1
        if st["issues saved"] % 5 == 0: print(dict(st), int(time.time() - T0), "s", flush=True)
    print("end", dict(st), "left", max(0, len(todo) - st["issues saved"]))
