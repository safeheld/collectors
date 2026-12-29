"""Central Bank of Iceland: its list of supervised entities, in the licence register's own row format, to src/lic/extra/is_cbi.csv.gz.
The page draws its table with script, so it is read with a browser. The bank answered our letter on 29 December 2026 with this page and
its terms (cb.is/copyright-and-disclaimer): free to store, copy and pass on, source cited, nothing changed. Counts only are printed."""
import collections, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__)); from weblib_rows import save
from playwright.sync_api import sync_playwright
U = "https://cb.is/financial-supervision/regulated-activities/supervised-entities/"
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_page(); g.goto(U, wait_until="networkidle", timeout=120000)
    g.wait_for_selector("main table tbody tr:nth-child(60)", timeout=90000, state="attached"); page = g.content(); b.close()   # the page forbids running code in it, so its finished text is read instead
body = re.search(r"<table.*?</table>", page[page.index("<main"):], re.S).group(0); clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
raw = [[clean(c) for c in re.findall(r"<td\b.*?</td>", r, re.S)] for r in re.findall(r"<tr\b.*?</tr>", body, re.S)]; raw = [r for r in raw if r]
HEAD = ("Operation", "Name", "SSN", "Address", "Postal code", "City"); rows, left = [], 0
for r in raw:
    if len(r) < 6: continue
    op, name, no, addr, post, city = (re.sub(rf"^{h}\s*[:\n]?\s*", "", c).strip() for h, c in zip(HEAD, r))
    no = re.sub(r"\D", "", no)
    if not name or len(no) != 10 or no[0] not in "4567": left += 1; continue   # an Icelandic number that starts with 0 to 3 belongs to a private person: never kept
    rows.append({"key": f"IS-CBI:{no}:{op}", "register": "Central Bank of Iceland supervised entities", "name": name, "country": "IS", "state": "",
                 "licence_type": f"{op} (Central Bank of Iceland)", "reference": no, "status": "Supervised", "address": ", ".join(x for x in (addr, f"{post} {city}".strip()) if x),
                 "source_url": U, "detail": json.dumps({"kennitala": no})})
print("rows on the page", len(raw), "kept", len(rows), "left out", left, dict(collections.Counter(x["licence_type"].split(" (")[0] for x in rows)), flush=True)
if len(rows) < 80: sys.exit("too few rows: the held copy stays")
save("is_cbi", rows)
