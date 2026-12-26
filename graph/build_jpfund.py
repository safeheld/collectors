"""jpfund-v1: who runs the private funds sold in Japan, Japanese and foreign: the list of operators who notified the Financial Services Agency under article 63 of the Financial Instruments and Exchange Act (whole Excel files, renewed every month,
Public Data License 1.0, business use allowed with the source named: https://www.fsa.go.jp/en/rules/index.html ): https://www.fsa.go.jp/menkyo/menkyoj/tokurei.html . One in three operators is a foreign fund company: United States, Luxembourg, Cayman
Islands, Hong Kong, Singapore, whose own registers name nobody. Kept: operator, its corporate number where it has one, country, website, day of the last notification, every director, officer and managing member with the title,
and the person who acts for a managing member that is itself a company. Operators ordered to stop, or who cannot be reached, are marked. Not kept: telephone, street address, operators who are private persons.
Prints counts only.   Usage: build_jpfund.py [test] [folder with the four files]"""
import collections, datetime, io, os, re, sys, unicodedata, zipfile
import xml.etree.ElementTree as ET
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *; from firmname import firm; import foreign
st = collections.Counter(); BASE = "https://www.fsa.go.jp/menkyo/menkyoj/tokurei/"; DIR = next((a for a in ARGS if os.path.isdir(a)), None); NONE = {"", "―", "－", "-", "ー", "—", "−", "‐", "なし"}
def sheet(f):   # the first sheet, row by row, as {column letter: text}
    z = zipfile.ZipFile(io.BytesIO(open(f"{DIR}/{f}", "rb").read() if DIR else curl(BASE + f, 300))); S = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")):   # the reading aid printed over Chinese characters (rPh) is not part of the text
            S.append("".join(t.text or "" for p in si if not p.tag.endswith("}rPh") for t in p.iter() if t.tag.endswith("}t")))
    for _, row in ET.iterparse(z.open("xl/worksheets/sheet1.xml")):
        if not row.tag.endswith("}row"): continue
        c = {}
        for x in row:
            v = next((y.text for y in x if y.tag.endswith("}v")), None)
            if v is not None: c[re.match(r"[A-Z]+", x.get("r"))[0]] = S[int(v)] if x.get("t") == "s" else v
            elif x.get("t") == "inlineStr": c[re.match(r"[A-Z]+", x.get("r"))[0]] = "".join(t.text or "" for t in x.iter() if t.tag.endswith("}t"))
        yield c; row.clear()
tx = lambda s: "" if str(s or "").strip() in NONE else unicodedata.normalize("NFKC", str(s or "")).strip()
JORG = re.compile(r"会社|法人|組合|銀行|信託|信用金庫|公庫|基金|協会|機構|リミテッド|エルエルシー|エル・エル・シー|エルピー|エル・ピー|ピーティーイー|インク|コーポレーション|カンパニー|\b(S\.?\s?[aà]\.?\s?r\.?\s?l|GP|LP|L\.P|LLC|L\.L\.C|Ltd|Limited|Inc|Pte|SCSp|SICAV|S\.?A|KK|GK|G\.K|K\.K|B\.V|GmbH|AG|PLC|LLP)\b\.?", re.I)
org = lambda s: bool(JORG.search(s)) or not re.search(r"[぀-ヿ一-鿿]", s) and (is_org(s) or firm(s))
LAND = [("KY", r"cayman"), ("LU", r"luxemb?[ou]+rg"), ("HK", r"hong\s*kong|香港"), ("SG", r"singapore|シンガポール"), ("GB", r"united kingdom|england|\bU\.?K\.?$|london|scotland"), ("JE", r"jersey(?!.*(u\.?s|united states))|\bJE\d"), ("GG", r"guernsey|\bGY\d"), ("IL", r"israel"), ("FR", r"france"), ("IE", r"ireland"), ("NL", r"netherlands"), ("DE", r"germany"), ("CH", r"switzerland"), ("SE", r"sweden"), ("DK", r"denmark"), ("FI", r"finland"), ("NO", r"norway"),
        ("TW", r"taiwan|台湾"), ("KR", r"korea|韓国"), ("CN", r"china|中国(?!地方)"), ("IN", r"\bindia$"), ("MY", r"malaysia"), ("TH", r"thailand"), ("VN", r"viet\s*nam"), ("ID", r"indonesia"), ("AU", r"australia"), ("CA", r"canada"), ("AE", r"emirates|dubai|abu dhabi"), ("VG", r"british virgin"), ("BM", r"bermuda"), ("MU", r"mauritius"), ("ES", r"\bspain"), ("IT", r"\bitaly"), ("BE", r"belgium"), ("AT", r"austria"), ("US", r"\bU\.?\s?S\.?\s?A?\.?$|united states|\b(CA|NY|MA|CT|TX|IL|FL|NV|WA|DE)\.?,? \d{5}")]
def country(a): a = clean(a); return "JP" if re.search(r"[都道府県市区]|japan|tokyo", a, re.I) else next((c for c, p in LAND if re.search(p, a, re.I)), None)
def day(n):
    try: return (datetime.date(1899, 12, 30) + datetime.timedelta(int(float(n)))).isoformat() if 30000 < float(n) < 60000 else None
    except (TypeError, ValueError): return None
OPS = {}
for f, first, state in (("011.xlsx", "B", None), ("021.xlsx", "A", "ordered to stop by the Financial Services Agency"), ("03.xlsx", "A", "cannot be reached, says the Financial Services Agency")):
    k = [chr(ord(first) + i) for i in range(16)]; started = False   # name, corporate number, bureau, representative, title, two kinds of business, address, telephone, website, ... newest notification
    for r in sheet(f):
        if not started: started = "(Name of Notifier)" in str(r.get(k[0]) or "") or "NameofNotifier" in re.sub(r"\s", "", str(r.get(k[0]) or "")); continue
        nm, n = clean(tx(r.get(k[0]))), re.sub(r"\D", "", tx(r.get(k[1])))
        if not nm: continue
        st["operators listed"] += 1; OPS[nm, clean(tx(r.get(k[2])))] = {"n": n if len(n) == 13 else None, "c": "JP" if len(n) == 13 and not country(tx(r.get(k[7]))) else country(tx(r.get(k[7]))), "web": clean(tx(r.get(k[9]))), "d": day(r.get(k[14])), "s": state, "p": [(tx(r.get(k[3])), clean(tx(r.get(k[4]))))]}
    if not started: raise SystemExit(f"{f}: heading not found, nothing written")
started = False
for f, a in (("013.xlsx", "BCDE"), ("023.xlsx", "ABCD")):   # every officer
    started = False
    for r in sheet(f):
        if not started: started = "Title" in str(r.get(a[3]) or ""); continue
        o = OPS.get((clean(tx(r.get(a[0]))), clean(tx(r.get(a[1]))))); who = tx(r.get(a[2])); st["officer lines"] += bool(who)
        if o and who: o["p"].append((who, clean(tx(r.get(a[3])))))
        elif who: st["officer of an operator not in the list, left out"] += 1
    if not started: raise SystemExit(f"{f}: heading not found, nothing written")
TITLE = [(r"職務執行者", "Acts for the managing member"), (r"代表取締役.*社長|代表取締役社長", "Representative director, president"), (r"代表取締役", "Representative director"), (r"社外取締役", "Outside director"), (r"取締役", "Director"), (r"監査役", "Statutory auditor"), (r"代表社員", "Managing member"), (r"業務執行社員", "Managing member"), (r"代表理事", "Representative director"), (r"理事", "Director"), (r"監事", "Auditor"), (r"会計参与", "Accounting adviser"), (r"代表執行役", "Representative executive officer"), (r"執行役", "Executive officer"), (r"無限責任組合員", "General partner"), (r"清算人", "Liquidator"), (r"代表者", "Representative"), (r"使用人", "Employee named by decree")]
title = lambda t: next((e for p, e in TITLE if re.search(p, t)), None) or (t[:70] if re.search("[A-Za-z]{3}", t) else "Officer")
OWNER = re.compile(r"^(managing (member|partner)|general partner|sole member|member|sole shareholder)$", re.I)
def named(c, x):   # a company known by its name alone; foreign.bid reads Latin letters only, so a name in Japanese script is kept as written
    return foreign.bid(c, None, x)[0] if len("".join(norm(x))) >= 4 and not re.search(r"[぀-ヿ一-鿿]", x) else company_bid("FOREIGN-NAME", f"{c or 'ZZ'}|{re.sub(r'[\s・.,()（）]', '', x).upper()}")
W = writer("jpfund-v1"); seen = set()
for (nm, bureau), o in OPS.items():
    if not o["n"] and not org(nm): st["private person as operator, left out"] += 1; continue
    ev = no({"src": "jp-fsa-funds", "as_of": o["d"], "seen": DAY, "url": "https://www.fsa.go.jp/menkyo/menkyoj/tokurei.html"}); c = o["c"]
    if o["n"]: b = company_bid("JP-CN", o["n"]); W.put("ids", b, {"id": f"JP-CN:{o['n']}", "bid": b, "method": "official_id"})
    else: b = named(c, nm)
    st["operators"] += 1; st["operators with a corporate number"] += bool(o["n"]); st["operators abroad"] += c not in ("JP", None); st.update(["operators in " + c] if c in ("US", "LU", "KY", "HK", "SG", "GB") else []); web = re.sub(r"^https?://|/$", "", o["web"].split()[0].lower()) if o["web"] else ""
    if b not in seen: seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"JP-CN:{o['n']}"] if o["n"] else None, "country": c, "identity": None if o["n"] else "unresolved", "website": web if re.fullmatch(r"[\w.-]+\.[a-z]{2,}(/\S*)?", web) else None, "activity": "Runs or sells private funds in Japan (notified under article 63)", "status": o["s"], "ev": ev}))
    done = set(); st["operators with a named person or company in charge"] += bool([1 for w, t in o["p"] if w])
    for who, t in o["p"]:
        if not who: continue
        m = re.split(r"\s*[\n(（]?\s*(?:業務執行社員)?\s*職務執行者\s*[:：]?\s*", who, maxsplit=1); names = [(clean(m[0]), title(t))] + ([(clean(m[1]).strip("()（） "), "Acts for the managing member")] if len(m) == 2 else [])
        for x, role in names:
            x = re.sub(r"\s*[(（].*$", "", x).strip() if not org(x) else x; key = " ".join(sorted(norm(x))) if not re.search(r"[぀-ヿ一-鿿]", x) else re.sub(r"\s", "", x)
            if len(x) < 2 or len(x) > 120 or (key, role) in done or x == nm: continue
            done.add((key, role)); own = bool(OWNER.search(role))
            if org(x):
                y = named(c if c != "JP" or re.search(r"会社|法人|組合", x) else None, x); st["companies named as managing member, partner or officer"] += 1
                if y not in seen: seen.add(y); W.put("entities", y, no({"bid": y, "kind": "company", "name": x, "country": c if c != "JP" or re.search(r"会社|法人|組合", x) else None, "identity": "unresolved", "ev": ev}))
            else:
                y = person_bid(f"JP-FSA-LOCAL:{b}|{key}"); st["people"] += y not in seen
                if y not in seen: seen.add(y); W.put("entities", y, {"bid": y, "kind": "person", "name": x.title() if x.isupper() else x, "method": "unresolved_local"})
            live = not o["s"]; link(W, {"from": y, "to": b, "type": "controls" if own else "officer_of", "role": role + (" (an owner, share not stated)" if own else ""), "as_of": o["d"], "status": "active" if live else "stated_on_date", "basis": "source_states", "conf": 0.8, "method": "country+name" if org(x) else "unresolved_local", "ev": ev}); st["posts"] += 1
if not TEST and st["operators"] < 3500: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
