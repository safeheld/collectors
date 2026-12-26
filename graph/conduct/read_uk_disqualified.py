"""uk-disqualified-directors: United Kingdom, Companies House, register of disqualifications: every person currently banned from acting as a company director, with the start and end of the ban,
the law used, whether by court order or undertaking, and the companies whose conduct led to it. Read from the public register pages (A to Z lists, then one page per person); no key or sign-in.
Kept: name, ban dates, reason and the company names. Never read into the output: date of birth, nationality and the address. Companies House pages carry no company number here, so the company
joins by its exact registered name, which is unique in the UK. Page by page: about 50 names a list page. Run: python3 -I read_uk_disqualified.py   (LIMIT=60 for a sample; LETTERS=AB)."""
import html, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
BASE = "https://find-and-update.company-information.service.gov.uk"; O = Out("uk-disqualified-directors", 3000); people = 0
def text(s): return clean(html.unescape(re.sub(r"<[^>]+>", " ", s)))
def field(block, label):
    m = re.search(r"<dt[^>]*>\s*" + label + r"\s*</dt>\s*<dd[^>]*>(.*?)</dd>", block, re.S); return text(m.group(1)) if m else ""
def uk(s):
    m = re.search(r"(\d{1,2}) (\w+) (\d{4})", s or ""); mo = "January February March April May June July August September October November December".split()
    return f"{m.group(3)}-{mo.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}" if m and m.group(2) in mo else None
for letter in (os.environ.get("LETTERS") or "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    page = 1
    while not O.full():
        p = get(f"{BASE}/register-of-disqualifications/{letter}?page={page}").decode("utf8", "replace"); p = re.sub(r"<script.*?</script>", "", p, flags=re.S)
        links = re.findall(r'href="(/disqualified-officers/(natural|corporate)/[^"]+)"[^>]*>(.*?)</a>', p, re.S)
        if not links: break
        for href, kind, nm in links:
            if O.full(): break
            d = get(BASE + href).decode("utf8", "replace"); d = re.sub(r"<script.*?</script>", "", d, flags=re.S); people += 1; O.st["people or bodies read"] += 1
            for block in re.split(r'<h3|<h2', d)[1:]:   # one block per disqualification
                start, end = uk(field(block, "Start date")), uk(field(block, "End date"))
                if not start: continue
                how = text(block.split(">", 1)[1].split("<", 1)[0]) if ">" in block else ""; cos = field(block, "Disqualified for conduct while acting for"); why = field(block, "Reason"); ref = field(block, "Case Reference")
                O.put(start, "UK Insolvency Service and courts (Companies House register)", text(nm), "debarred", "company direction", None, BASE + href, f"Disqualified from acting as a company director from {start} to {end or "a date not stated"} ({'undertaking' if 'ndertaking' in how else 'court order'}); {why[:120]}", "GBP", "GB", end,
                      kind="company" if kind == "corporate" else "person", ref=ref, companies=[clean(c) for c in re.split(r"\s{2,}|,\s(?=[A-Z0-9])", cos) if clean(c)][:20] or None)
            time.sleep(0.2)
        if f"?page={page + 1}" not in p: break
        page += 1
O.close()
