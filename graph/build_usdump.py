"""usdump-v1: every foreign exporter and producer named by the United States Department of Commerce in its reviews of anti-dumping and anti-subsidy duties, with the product, the case number and the period: tens of thousands of firms, most of them Chinese.
Source: "Initiation of Antidumping and Countervailing Duty Administrative Reviews", Federal Register, about one a month since 1996. The list of notices comes from the Federal Register's open interface, the text from govinfo.gov, the government's own site for programs (its robots file allows both).
Licence: work of the United States government, public domain (17 U.S.C. 105). It shows that a firm sold the product to the United States or asked for its own duty rate; it is not a finding against the firm, and each record says so.
Prints counts only.   Usage: build_usdump.py [test] [folder holding notices already fetched]"""
import os, sys, collections, re, json, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from foreign import bid as foreign_bid; from firmname import firm; from supply_shape import is_org as orgname; import pycountry
DIR = next((a for a in ARGS if os.path.isdir(a)), None); st = collections.Counter(); by = collections.Counter(); API = "https://www.federalregister.gov/api/v1/documents.json"; PAGE = "https://www.govinfo.gov/content/pkg/FR-{d}/html/{n}.htm"
FIX = {"THE PEOPLE'S REPUBLIC OF CHINA": "CN", "PEOPLE'S REPUBLIC OF CHINA": "CN", "PRC": "CN", "CHINA": "CN", "SOCIALIST REPUBLIC OF VIETNAM": "VN", "VIETNAM": "VN", "REPUBLIC OF KOREA": "KR", "SOUTH KOREA": "KR", "KOREA": "KR", "TAIWAN": "TW", "TURKEY": "TR", "REPUBLIC OF TURKEY": "TR", "REPUBLIC OF TURKIYE": "TR", "TURKIYE": "TR", "RUSSIA": "RU", "RUSSIAN FEDERATION": "RU", "UNITED KINGDOM": "GB", "CZECH REPUBLIC": "CZ", "IRAN": "IR", "SULTANATE OF OMAN": "OM", "UNITED ARAB EMIRATES": "AE", "THE NETHERLANDS": "NL", "MACEDONIA": "MK", "HONG KONG": "HK", "SLOVAK REPUBLIC": "SK", "KINGDOM OF MOROCCO": "MA", "MOLDOVA": "MD", "VENEZUELA": "VE", "BOLIVIA": "BO"}
CASE = re.compile(r"\b([AC])[-\s]?(\d{3})[-\s](\d{3})\b")
def iso2(c):
    c = clean(re.sub(r"[^A-Za-z' ]", " ", c)).upper().replace("’", "'"); c = re.sub(r"^THE ", "", c) if c not in FIX else c
    if c not in FIX:
        try: FIX[c] = pycountry.countries.lookup(c).alpha_2
        except LookupError: FIX[c] = None
    return FIX[c]
def firms(lines):   # one firm a line; a line set further in carries on the one before
    out = []
    for n, t in lines:
        if out and n > out[0][1]: out[-1][0] += " " + t
        else: out.append([t, n]); out[0][1] = min(out[0][1], n)
    for t, _ in out:
        t = clean(re.sub(r"\\\d+\\|\.{3,}.*$|\s+\d{1,2}/\d{1,2}/\d{2,4}.*$|\\\\", "", t)).strip(" .;,")
        for x in re.split(r";\s+|(?<=Ltd)\./\s?(?=[A-Z])|(?<=Inc)\./\s?(?=[A-Z])|(?<=Ltd)\.(?=[A-Z][a-z]{3})", t):
            alt = [clean(a) for a in re.findall(r"\((?:a\.?/?k\.?/?a\.?|also known as|formerly(?: known as)?|f\.?/?k\.?/?a\.?|d\.?/?b\.?/?a\.?|doing business as)\s+([^)]+)\)", x, re.I)]; x = clean(re.sub(r"\((?:a\.?/?k\.?/?a|also known|formerly|f\.?/?k\.?/?a|d\.?/?b\.?/?a|doing business)[^)]*\)", "", x, flags=re.I)).strip(" .;,/")
            x, *more = re.split(r"\s+(?:a\.?/?k\.?/?a\.?|f\.?/?k\.?/?a\.?|also known as|formerly known as)\s+", x, flags=re.I); alt += [clean(m) for m in more]
            if 4 <= len(x) <= 140 and re.search(r"[A-Za-z]{3}", x) and not CASE.search(x) and not re.search(r"Proceedings|^None$|^Page \d", x): yield x, alt
PER = re.compile(r"(\d{1,2}/\d{1,2}/\d{2,4})\s?-{1,2}\s?(\d{1,2}/\d{1,2}/\d{2,4})"); ACC = re.compile(r"\[([A-Za-z])(?:acute|grave|uml|tilde|circ|cedil|ring|caron|slash|Uuml)\]", re.I)
def parse(t):   # the lay-out changed four times in thirty years: country, then product with its case number, then the firms, each at any depth
    t = ACC.sub(r"\1", html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\r", "")); c = cur = None; buf, F = [], []
    for l in t.split("\n"):
        s = l.strip(); n = len(l) - len(l.lstrip())
        if not s or s.startswith("[[Page"): continue
        if re.match(r"-{8,}|\*{4,}", s) or re.search(r"Proceedings\W*$", s) or re.match(r"Suspension Agreements", s, re.I):
            if cur and F: yield cur, F
            c = cur = None; buf, F = [], []; continue
        m = re.match(r"([A-Z][A-Za-z'\u2019 .()]{2,60}?)\s?:\s*(.*)$", s) if n < 4 else None; k = iso2(m.group(1)) if m else None
        if k:
            if cur and F: yield cur, F
            c, cur, buf, F = k, None, [], []; s = m.group(2)
            if not s.strip(" ."): continue
        if not c: continue
        m = CASE.search(s)
        if m:
            if cur:
                while F and (F[-1][0] < n or not s[:m.start()].strip(" (,")) and not firm(F[-1][1]) and len(buf) < 3: buf.insert(0, F.pop()[1])   # the product began on the line before
                if F: yield cur, F
            q = PER.search(s); g = clean(re.sub(r"\.{3,}|\\\d+\\", " ", PER.sub("", " ".join(buf + [s[:m.start()]])))).strip(" ,.;:(")
            cur = {"c": c, "case": "-".join(m.groups()), "product": g[:140], "period": q.groups() if q else None}; buf, F = [], []
        elif cur:
            if not cur["period"] and PER.search(s) and not F: cur["period"] = PER.search(s).groups(); s = PER.sub("", s).strip(" .")
            if s.strip(" ."): F.append((n, s))
        else: buf.append(s)
    if cur and F: yield cur, F
CNP = re.compile(r"^(SHANGHAI|BEIJING|TIANJIN|CHONGQING|ZHEJIANG|JIANGSU|SHANDONG|GUANGDONG|GUANGZHOU|SHENZHEN|DONGGUAN|FOSHAN|ZHONGSHAN|HEBEI|HENAN|HUBEI|HUNAN|ANHUI|FUJIAN|XIAMEN|JIANGXI|SICHUAN|CHENGDU|LIAONING|DALIAN|SHENYANG|JILIN|SHANXI|SHAANXI|YUNNAN|GUANGXI|HAINAN|QINGDAO|JINAN|YANTAI|WEIFANG|NINGBO|HANGZHOU|WENZHOU|JIAXING|HUZHOU|SHAOXING|TAIZHOU|SUZHOU|WUXI|CHANGZHOU|NANJING|NANTONG|ZHENJIANG|WUHAN|CHANGSHA|ZHENGZHOU|XIAN|TANGSHAN|CANGZHOU)\b")
def home(c, nm):   # the notice files a firm under the country the goods come from; a firm whose own name begins with a Chinese city or province, or ends with another country, is filed where its name says
    u = " ".join(norm(nm)); return "CN" if CNP.match(u) and not re.search(r"\b(HK|HONG KONG|USA|TAIWAN|VIETNAM|THAILAND)\b", u) else "HK" if re.search(r"\b(HONG KONG|HK)\b", u) else "VN" if re.search(r"\bVIET ?NAM\b", u) else "TH" if re.search(r"\bTHAILAND\b", u) else c
def iso_us(x): m, d, y = x.split("/"); y = int(y); y += 0 if y > 99 else 2000 if y < 60 else 1900; return f"{y}-{int(m):02d}-{int(d):02d}"
N = []
for y in range(1996, int(DAY[:4]) + 1):
    d = json.loads(curl(f"{API}?conditions%5Bterm%5D=%22Administrative+Reviews%22&conditions%5Bagencies%5D%5B%5D=international-trade-administration&conditions%5Btype%5D%5B%5D=NOTICE&conditions%5Bpublication_date%5D%5Byear%5D={y}&per_page=1000&fields%5B%5D=title&fields%5B%5D=document_number&fields%5B%5D=publication_date", 90))
    N += [(r["document_number"], r["publication_date"]) for r in d["results"] if re.search(r"^(Notice of )?Initiation of .*(Antidumping|Countervailing).*Reviews?", r["title"], re.I) and not re.search(r"sunset|five-year|new shipper|changed circ|circumvention|scope", r["title"], re.I)]
print("notices listed", len(N), flush=True); X = {}; empty = 0
for n, d in sorted(N, key=lambda x: x[1]):
    p = f"{DIR}/{n}.htm" if DIR else None; t = open(p, "rb").read() if p and os.path.exists(p) else curl(PAGE.format(d=d, n=n), 120); k = 0
    for h, b in parse(t.decode("utf-8", "replace")):
        for nm, alt in firms(b):
            if not (firm(nm) or orgname(nm) or re.search(r"\b(FACTORY|MILLS?|WORKS|EXP(ORT)?|IMP(ORT)?|IND(USTRY|USTRIES)?|MFG|SEAFOODS?|FOODS?|HARDWARE|TOOLS?|PRODUCTS|FURNITURE|STEEL|PLASTICS?|PAPER|TEXTILES?)\b", nm, re.I)): st["name without a sign of a firm, left out"] += 1; continue
            hc = home(h["c"], nm); b0 = foreign_bid(hc, None, nm)[0]; e = X.setdefault(b0, {"name": nm, "c": hc, "alt": set(), "k": {}}); e["alt"].update(alt); z = e["k"].setdefault(h["case"], {"p": h["product"], "o": h["c"], "a": d, "z": d, "n": set(), "u": PAGE.format(d=d, n=n), "per": h["period"]}); z["n"].add(n)
            if d >= z["z"]: z.update({"z": d, "u": PAGE.format(d=d, n=n), "per": h["period"] or z["per"], "p": h["product"] or z["p"]})
            z["a"] = min(z["a"], d); k += 1; st["namings read"] += 1
    empty += not k
print("notices with no firm read", empty, flush=True); W = writer("usdump-v1")
for b, e in X.items():
    c = e["c"]; by[c] += 1; st["firms"] += 1; z = max(q["z"] for q in e["k"].values()); ev = {"src": "us-commerce-duty-reviews", "seen": DAY, "as_of": z}
    W.put("entities", b, no({"bid": b, "kind": "company", "name": e["name"], "other_names": sorted(e["alt"])[:5], "country": c, "identity": "unresolved", "method": "name+country", "conf": 0.6, "activity": "Exports or makes " + "; ".join(sorted({q["p"] for q in e["k"].values() if q["p"]})[:4]), "ev": ev}))
    for k, q in e["k"].items():
        per = [iso_us(x) for x in q["per"]] if q["per"] else [None, None]
        W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "duty_review", "class": "anti-dumping duty" if k[0] == "A" else "anti-subsidy duty", "case_no": k, "product": q["p"], "goods_from": q["o"], "country_of_sale": "US", "from_date": q["a"], "to_date": q["z"], "reviews": len(q["n"]), "period_from": per[0], "period_to": per[1], "note": "Named as an exporter or producer in a review of the duty. Not a finding against the firm.", "basis": "source_states", "conf": 0.9, "method": "name_as_published", "ev": {**ev, "url": q["u"]}})); st["firm and case"] += 1
st["cases"] = len({k for e in X.values() for k in e["k"]}); st["Chinese firms"] = by["CN"]; print("by country", by.most_common(15), flush=True)
if not TEST and (st["firms"] < 10_000 or empty > 0.5 * len(N)): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
