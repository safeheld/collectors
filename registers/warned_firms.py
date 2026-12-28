"""Firms that financial regulators warn the public about, each read from the regulator's own open list, and added to the warnings the service already holds.
 au ASIC, Moneysmart investor alert list (open licence: source and date named, the list is not exhaustive)   be FSMA, Belgium (CC BY 4.0)
 jp Financial Services Agency, Japan (Public Data License 1.0)                                               in_ Reserve Bank of India (reproduction allowed with acknowledgement)
A firm copied by a fraudster is marked as a clone: the genuine firm must never be shown as warned about. A list that comes back short keeps what was read last time.
Writes src/watchlists/warnings_more.jl.gz: [name (web addresses), list, reason, day, link]. Prints counts only.   Usage: warned_firms.py [codes...]"""
import collections, sys, unicodedata
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from weblib import *; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
SHARED = re.compile(r"(^|\.)(facebook|instagram|twitter|x|youtube|tiktok|telegram|t|whatsapp|wa|google|apple|microsoft|github|reddit|linkedin|pinterest|medium|discord|line|naver|kakao|bit|linktr|youtu|fb|moneysmart|gmail|outlook|hotmail|yahoo)\.(com|me|gg|ly|ee|be|org|net|jp|gov\.au)$")
FAKE = re.compile(r"clone|imperson|impost|purport|falsely|fake|fraudulent (?:website|social|mobile)", re.I); MON = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
clean = lambda hs: list(dict.fromkeys(h for h in hs if h and not SHARED.search(h))); k = lambda s: re.sub(r"[^\w]", "", s.lower())[:60]
ROWS = collections.defaultdict(list); DRY = os.environ.get("DRY"); st0 = collections.Counter()
def emit(code, reg, cc, page, items, state=""):   # items: (name, kind, day, [hosts], note, link)
    seen = set()
    for nm, kind, d, hs, note, link in items:
        nm = re.sub(r"\s+", " ", nm or "").strip() or (hs[0] if hs else ""); fake = bool(FAKE.search(f"{nm} {kind} {note}"))
        nm = re.sub(r"(?i)^(?:clone|impersonation|imposter|impostor) of (?:the )?", "", nm); hs = [h for h in clean(hs) if h not in nm.lower()]
        if not nm or "@" in nm or (k(nm), d) in seen: continue
        seen.add((k(nm), d)); why = kind or "Unauthorised firm"
        ROWS[reg].append([nm[:200] + (f" ({', '.join(hs[:12])})" if hs else ""), reg, f"Clone of a genuine firm: {why[0].lower()}{why[1:]}" if fake else why, d if len(d) == 10 else (d + "-01" if len(d) == 7 else ""), link or page])
def au():
    d = json.loads(get("https://static.moneysmart.gov.au/_data/investor-alert-list.json")); flat = lambda v: " ".join(map(str, v)) if isinstance(v, list) else str(v or "")
    emit("au", "ASIC investor alert list", "AU", "https://moneysmart.gov.au/check-and-report-scams/investor-alert-list", [(x["nameMandatory"], {"Imposter": "Imposter of a genuine firm"}.get(x["investorAlertCategoryMandatory"].strip(), "Unlicensed firm"), (x.get("dateAdded") or x.get("dateUpdated") or "")[:10], [host(h) for h in re.split(r"[\s,;]+", flat(x.get("websites")))] + hosts(x["nameMandatory"]), flat(x.get("otherInformationAliases")), "") for x in d])
def jp():
    out = []; u = "https://www.fsa.go.jp/ordinary/chuui/mutouroku"
    def day(s): m = re.search(r"(令和|平成)\s*(元|\d+)年\s*(\d+)月", unicodedata.normalize("NFKC", s or "")); return f"{(2018 if m[1] == '令和' else 1988) + (1 if m[2] == '元' else int(m[2]))}-{int(m[3]):02d}" if m else ""
    for f, kind in (("01", "Unregistered financial firm in Japan"), ("03", "Unregistered financial firm outside Japan")):
        for r in xlsx(get(f"{u}/{f}.xlsx")):
            r += [""] * 5; d = day(r[4])
            if d: nm = r[0].split("\n")[0]; out.append((nm, kind, d, hosts(r[0].split("\n")[0]) + [h for q in re.findall(r"(?:サービス名?の?名称|サービス名|サイト名)[^「]{0,8}((?:「[^」]*」[、及び]*)+)", re.split(r"なお|である。当該業者は|同一|類似", r[3].replace("\n", ""))[0]) for h in hosts(q)], re.sub(r"\s+", " ", r[3])[:250], ""))   # the second line names a person: not kept
    emit("jp", "Japan FSA list of unregistered firms warned", "JP", u + ".html", out)
def jpcold():   # firms that telephone investors out of the blue and bodies that do not exist, in English
    u = "https://www.fsa.go.jp/en/refer/cold/index.html"; out = []
    for f, what in dict.fromkeys(re.findall(r'<a href="(/ordinary/cold/[\w-]+\.xlsx)"[^>]*>(.*?)</a>', get(u, text=True))):
        for r in xlsx(get("https://www.fsa.go.jp" + f)):
            r += [""] * 5; m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})", r[4])
            if m and r[0].strip(): out.append((r[0].split("\n")[0], "Government body that does not exist" if "xist" in T(what) else "Unregistered firm that cold-calls investors", f"{m[2]}-{MON[m[1][:3].lower()]:02d}", hosts(r[3]), "", ""))
    emit("jpcold", "Japan FSA alert on cold calling", "JP", u, out)
def in_():
    u = "https://www.rbi.org.in/scripts/bs_viewcontent.aspx?Id=4235"; t = get(u, text=True); m = re.search(r"Updated as on (\w+ \d+, \d{4})", t); d = ""
    if m: a = m[1].replace(",", "").split(); d = f"{a[2]}-{MON[a[0][:3].lower()]:02d}-{int(a[1]):02d}"
    emit("in", "Reserve Bank of India alert list of unauthorised forex platforms", "IN", u, [(c[1], "Not authorised to deal in forex", d, [host(x) for x in re.split(r"[\s,;]+", c[2])], "date is the list's own date", "") for c in cells(t) if len(c) == 3 and c[0].isdigit()])
def be():
    u = "https://www.fsma.be/en/warnings/companies-operating-unlawfully-in-belgium"; out = []; p = 0; prev = None
    while p < 60:
        rs = re.findall(r'(?is)<tr>\s*<td headers="view-title(.*?)</tr>', get(f"{u}?page={p}", text=True))
        if not rs or rs == prev: break
        prev = rs; p += 1
        for r in rs:
            c = re.split(r'<td headers="', r); li = lambda s: [T(x) for x in re.findall(r"(?s)<li[^>]*>(.*?)</li>", s)] or ([T(s.partition(">")[2])] if T(s.partition(">")[2]) else []); by = {re.match(r"[\w-]+", x)[0]: x for x in c[1:]}; g = lambda w: next((v for q, v in by.items() if w in q), "")
            a = re.search(r'href="([^"]+)"', c[0]); ti = T(c[0].partition(">")[2]); names = li(g("company-name")); ws = clean(h for x in li(g("website")) for h in ([host(x)] if host(x) else hosts(x))); d = re.search(r'datetime="(\d{4}-\d\d-\d\d)', r) or re.search(r"(\d\d)/(\d\d)/(\d{4})", T(r)); d = (d[1] if d and d.lastindex == 1 else f"{d[3]}-{d[2]}-{d[1]}") if d else ""; kind = "; ".join(li(g("warning-types"))) or "Unlawful offer in Belgium"
            for n in names: out.append((n, kind, d, hosts(n), ti, "https://www.fsma.be" + a[1] if a else ""))
            for h in ws: out.append((h, kind, d, [h], ti, "https://www.fsma.be" + a[1] if a else ""))
    print("   pages", p); emit("be", "FSMA Belgium warnings", "BE", u, out)
def hkma():   # websites, messages and accounts that copy a bank. The Authority's own open data service: its terms allow commercial use of the interface with the source named, and the list stands on DATA.GOV.HK
    B = "https://api.hkma.gov.hk/public/bank-svf-info/fraudulent-bank-scams?lang=en&pagesize=1000&offset="; out = []; k0 = 0
    while k0 < 20000:
        R = json.loads(get(B + str(k0)))["result"]["records"]
        for x in R:
            h = [host(y) for y in re.split(r"[\s,;]+", re.sub(r"\[([.\-/@:])\]", r"\1", (x.get("fraud_website_address") or "")).replace("hxxp", "http")) if y]
            if x.get("alleged_name"): out.append((x["alleged_name"], "Imposter of a genuine bank" + (f": {x['scam_type'].lower()}" if x.get("scam_type") else ""), x.get("issue_date") or "", h, "", x.get("pr_url") or ""))
        k0 += len(R)
        if len(R) < 1000: break
    emit("hkma", "HKMA Hong Kong list of fake bank websites", "HK", "https://www.hkma.gov.hk/eng/smart-consumers/beware-of-fraudsters/", out)
def ie():   # free to reuse without asking, subject to the bank's own notice (centralbank.ie/fns/re-use-of-public-sector-information)
    u = "https://www.centralbank.ie/regulation/how-we-regulate/authorisation/unauthorised-firms/search-unauthorised-firms"; t = get(u, text=True); out = []
    for nm, land, d, link in re.findall(r'"firmName": decodeTitle\("(.*?)"\),\s*"country": "(.*?)",\s*"warningDate": "(.*?)".*?"url": decodeTitle\("(.*?)"\)', t, re.S):
        m = re.match(r"(\d\d)/(\d\d)/(\d{4})", d); nm = html.unescape(nm); fake = bool(re.search(r"\bclone\b", nm, re.I)); nm = re.sub(r"(?i)\s*\((?:clone)\)", "", nm)
        for x in re.split(r"\s+(?:and/or|/)\s+", nm): out.append((x, "Imposter of a genuine firm" if fake else "Unauthorised firm", f"{m[3]}-{m[2]}-{m[1]}" if m else "", hosts(x), "", link))
    emit("ie", "Central Bank of Ireland warnings", "IE", u, out)
def it():   # reuse for information with the source named (consob.it, legal information): each notice names the firm in quotation marks and its websites in brackets
    u = "https://www.consob.it/web/consob-and-its-activities/warnings/latests"; t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", get(u, text=True)))); t = re.sub(r"\s+", " ", t); out = []
    M = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}; P = [(m.start(), f"{m[3]}-{M[m[2].lower()]:02d}-{int(m[1]):02d}") for m in re.finditer(r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4})\b", t)]
    for m in re.finditer(r'["\u201c]([^"\u201c\u201d]{2,90})["\u201d]\s*[\u2013-]?\s*\(([^()]{0,400}?(?:website|site|page|https?)[^()]{0,400})\)', t):
        day = next((d for i, d in reversed(P) if i <= m.start()), ""); hs = hosts(m[2]); out += [(m[1], "Firm without authorisation; website blocked in Italy", day, hs, "", "")] if hs else []
    emit("it", "CONSOB Italy warnings", "IT", u, out)
def sec():   # US government work, free to reuse. One table of about 1,700 names over 18 pages; for a genuine firm whose name was copied the list says so
    u = "https://www.sec.gov/enforce/public-alerts"; out = []; p = 0; prev = None; KIND = {"Unregistered Soliciting Entities": "Unregistered firm that solicits investors", "Impersonators of Genuine Firms": "Imposter of a genuine firm", "Fictitious Regulators": "Government body that does not exist"}
    while p < 40:
        rs = [c for c in cells(get(f"{u}?page={p}", headers=("User-Agent: Buckingham-Intelligence/1.0 (hello@safeheld.com)",), text=True)) if len(c) == 2 and c[1] in KIND]
        if not rs or rs == prev: break
        prev = rs; p += 1; time.sleep(1); out += [(re.sub(r"(?i)\s*\((?:imperson|clone)[^)]*\)", "", n), KIND[c], "", hosts(n), "", "") for n, c in rs]
    print("   pages", p); emit("sec", "US SEC list of unregistered soliciting entities (PAUSE)", "US", u, out)
GENUINE = re.compile(r"(^|\.)(crypto|coinbase|binance|kraken|gemini|okx|kucoin|robinhood|paypal|metamask|trustwallet|gumroad|cmegroup|nasdaq|goldmansachs|dydx|uniswap|etoro|saxobank|bitfinex|bybit|opensea|weebly|wixsite|webflow|godaddysites|wordpress|blogspot|netlify|vercel|herokuapp|github|zendesk|studentloanhelp|amazon|yahoo|bing|cloudfront|amazonaws)\.(com|io|org|net|exchange|us|app)$")
def dfpi():   # State of California, public domain. Complaints as the public sent them: the regulator says it has not checked them, and so do we. Kept only with the web address complained of; a name only when it stands in that address, so no genuine firm is named
    u = "https://dfpi.ca.gov/consumers/crypto/crypto-scam-tracker/"; out = []; A = {}
    for c in cells(get(u, text=True)):
        if len(c) != 5 or c[0] == "Primary Subject": continue
        fake = bool(re.search(r"(?i)impers|impost", c[0])); n = re.sub(r"\s*\((?=[^)]*\s[^)]*\s)[^)]*\)?", "", c[0])
        hs = [h for h in dict.fromkeys(hosts(n) + [h for h in (host(x) for x in re.split(r"[\s,;]+", c[3])) if h]) if not GENUINE.search(h)]
        if not hs: st0["no address"] += 1; continue
        w = " ".join(x for x in n.split() if not host(x) and "@" not in x).strip(" ,/-()"); flat = re.sub(r"[^a-z0-9]", "", " ".join(hs)); w = w if not fake and 4 < len(w) < 60 and any(len(q) > 4 and q in flat for q in re.findall(r"[a-z0-9]+", w.lower())) else hs[0]
        out.append((w, ("Imposter, r" if fake else "R") + "eported to the regulator as a scam by the public, not checked by it" + (f" ({c[2][:60].lower()})" if c[2] else ""), "", hs, "", ""))
        for a in re.findall(r"\b(?:0x[0-9a-fA-F]{40}|bc1[a-z0-9]{25,60}|[13][1-9A-HJ-NP-Za-km-z]{25,34}|T[1-9A-HJ-NP-Za-km-z]{33})\b", " ".join(c)): A.setdefault(a, hs[0])
    if len(A) >= 80 and __name__ == "__main__" and not DRY: store.put("src/watchlists/dfpi_wallets.json", json.dumps({"seen": time.strftime("%Y-%m-%d"), "link": u, "wallets": A}, ensure_ascii=False).encode())
    print("   wallets in complaints", len(A)); emit("dfpi", "California DFPI crypto scam tracker", "US", u, out)
def main():
    try: old = [json.loads(l) for l in gzip.decompress(store.get("src/watchlists/warnings_more.jl.gz")).decode().split("\n") if l]
    except Exception: old = []
    had = collections.defaultdict(list)
    for r in old: had[r[1]].append(r)
    for c in sys.argv[1:] or ["au", "be", "jp", "jpcold", "in_", "hkma", "ie", "it", "sec"]:   # dfpi paused 28 December 2026: the site's robots.txt now shuts out AI programs by name; what was read before stays as last read until the state answers
        try: globals()[c]()
        except Exception as e: print("NOT READ", c, type(e).__name__, flush=True)
    for reg, R in had.items():
        if len(ROWS[reg]) < 0.7 * len(R): print("kept from last time", reg, len(R), "read now", len(ROWS[reg]), flush=True); ROWS[reg] = R
    out = [r for R in ROWS.values() for r in R]; print({reg: len(R) for reg, R in ROWS.items()}, "clones", sum("Clone" in r[2] for r in out), "with a web address", sum("(" in r[0] for r in out), flush=True)
    if len(out) < 5000: raise SystemExit("too few warnings read: nothing written")
    store.put("src/watchlists/warnings_more.jl.gz", gzip.compress("\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in out).encode()))
if __name__ == "__main__": main()
