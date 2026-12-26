"""The companies that Europe's listed groups own, from the lists in their own yearly reports. Every listed group in the EU and the UK files its report in one electronic form, and marks the note that lists its subsidiaries
(filings.xbrl.org, the public index of these reports kept by XBRL International; each report is the company's own regulated publication). The newest report of each group is read; of the marked note only the short lines that carry
a company's name are kept, with the group's LEI, the day the year ended and the report's address. Matching to registered companies is done by graph/build_esefgroups.py. Prints counts only.
Stored: src/esef/groups/<part>.jl.gz.   Usage: esef_groups.py <part> <parts> | esef_groups.py test <a report's json file> ..."""
import collections, concurrent.futures as cf, gzip, html, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
A = "https://filings.xbrl.org"; H = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com"}; st = collections.Counter(); T0 = time.time()
def get(u, t=300):
    for k in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(u, safe=":/?&=%[]"), headers=H), timeout=t).read()
        except Exception as e:
            if getattr(e, "code", 0) in (404, 410): return b""
            time.sleep(4 * (k + 1))
    return b""
import urllib.parse
WANT = re.compile(r"SignificantInvestmentsInSubsidiaries|CompositionOfGroup|InterestsInSubsidiaries|InterestsInOtherEntities|InformationAboutConsolidatedStructuredEntities|SignificantInvestmentsInAssociates|InvestmentsInSubsidiaries|ListOf\w*(?:Subsidiar|Compan)|Significant\w*Subsidiar")
# the legal forms of company names, as they are written in these lists
FORM = re.compile(r"(?<![\w&])(?:S\.?\s?A\.?\s?S\.?|S\.?\s?A\.?\s?R\.?\s?L\.?|S\.?\s?à\s?r\.?\s?l\.?|S\.?\s?R\.?\s?L\.?|S\.?\s?p\.?\s?A\.?|S\.?\s?A\.?(?:\s?U\.?)?|S\.?\s?L\.?(?:\s?U\.?)?|S\.?\s?N\.?\s?C\.?|S\.?\s?C\.?\s?A\.?|S\.?\s?E\.?|A\.?\s?G\.?|KG(?:aA)?|GmbH|mbH|OHG|e\.?K\.?|N\.?\s?V\.?|B\.?\s?V\.?(?:B\.?A\.?)?|C\.?V\.?|A/S|ApS|K/S|P/S|A\.?S\.?|ASA|ANS|AB|Oy(?:j)?|Ltd|Limited|PLC|plc|LLP|LLC|L\.L\.C\.|Inc|Incorporated|Corp|Corporation|L\.?P\.?|Pty|Pte|Sdn\.?\s?Bhd|Bhd|K\.?K\.?|Sp\.?\s?z\s?o\.?\s?o\.?|S\.?K\.?A\.?|s\.?\s?r\.?\s?o\.?|a\.?\s?s\.?|v\.?o\.?s\.?|k\.?s\.?|d\.?\s?o\.?\s?o\.?|d\.?\s?d\.?|Kft|Zrt|Nyrt|Rt|OOO|OÜ|UAB|SIA|EOOD|OOD|EAD|AD|Lda|Ltda|S/A|Unipessoal|M\.?A\.?E\.?|A\.?E\.?(?:B\.?E\.?)?|E\.?P\.?E\.?|I\.?K\.?E\.?|Α\.?Ε\.?|Ε\.?Π\.?Ε\.?|Ι\.?Κ\.?Ε\.?|S\.?A\.?\s?de\s?C\.?V\.?)(?![\w])")
def lines(v):   # the note as short lines: a table row is one line, its cells divided by " | "
    v = re.sub(r"(?i)</t[dh]>", " | ", v); v = re.sub(r"(?i)</(?:tr|div|p|li|h\d)>|<br\s*/?>", "\n", v); v = re.sub(r"<[^>]*>", "", v); v = html.unescape(v).replace("\u00a0", " ").replace("\u200b", "")
    for l in v.split("\n"):
        l = re.sub(r"(?:\s*\|\s*)+", " | ", re.sub(r"[ \t\r]+", " ", l)).strip(" |")
        if l: yield l
def rows(j):   # company lines of one report, each once
    out = {}
    for x in j.get("facts", {}).values():
        c = x["dimensions"]["concept"].split(":")[-1]
        if not isinstance(x.get("value"), str) or len(x["value"]) < 200 or not WANT.search(c): continue
        L = list(lines(x["value"])); head = None
        for n, l in enumerate(L):
            if not FORM.search(l):
                if len(l) < 60: head = l   # a short line above, often the country the next companies are in
                continue
            for p in ([l] if len(l) <= 400 else re.findall(r".{1,380}(?:\s|$)", l)):
                near = " | ".join(y for y in L[n + 1:n + 4] if len(y) < 40 and not FORM.search(y)) if len(l) < 120 and "|" not in l else ""   # a list printed without a table puts country and share on the lines after the name
                out.setdefault(p, (c, head, near))
    return [[p, *v] for p, v in out.items()]
if __name__ == "__main__":
    if sys.argv[1] == "test":
        for f in sys.argv[2:]:
            R = rows(json.load(open(f))); print("=====", f, len(R)); [print("  ", r) for r in R[:: max(1, len(R) // 12)][:14]]
        raise SystemExit
    I, N = int(sys.argv[1]), int(sys.argv[2]); new = {}; p = 1
    while True:
        d = json.loads(get(f"{A}/api/filings?page%5Bsize%5D=200&page%5Bnumber%5D={p}&sort=-period_end") or b"{}"); L = d.get("data") or []
        for f in L:
            a = f["attributes"]; lei = str(a.get("fxo_id") or "")[:20]; e = str(a.get("period_end"))
            if not re.match(r"[A-Z0-9]{18}\d\d$", lei) or not a.get("json_url") or not "2022" < e <= time.strftime("%Y-%m-%d"): continue
            if lei not in new or e > new[lei][0]: new[lei] = (e, a["json_url"], a.get("country"))
        st["reports listed"] += len(L); p += 1
        if not L or st["reports listed"] >= (d.get("meta") or {}).get("count", 0): break
    print("groups with a report", len(new), dict(st), int(time.time() - T0), "s", flush=True)
    if len(new) < 3000: raise SystemExit("the list of reports is not whole: nothing stored")
    mine = [k for n, k in enumerate(sorted(new)) if n % N == I]; out = []
    def one(k):
        e, u, c = new[k]; b = get(A + u)
        try: R = rows(json.loads(b)) if b else None
        except ValueError: R = None
        return k, e, u, c, R
    with cf.ThreadPoolExecutor(3) as ex:
        for n, (k, e, u, c, R) in enumerate(ex.map(one, mine)):
            st["read"] += R is not None; st["not read"] += R is None
            if R: st["groups that list companies"] += 1; st["lines"] += len(R); out.append(json.dumps({"lei": k, "end": e, "url": A + u, "country": c, "rows": R}, ensure_ascii=False))
            if n % 100 == 99: print(n + 1, "of", len(mine), dict(st), int(time.time() - T0), "s", flush=True)
    if st["read"] < 0.8 * len(mine): raise SystemExit("too many reports did not open: nothing stored")
    store.put(f"src/esef/groups/{I:02d}.jl.gz", gzip.compress(("\n".join(out) + "\n").encode())); print("stored", dict(st), flush=True)
