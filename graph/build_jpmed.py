"""jpmed-v1: who owns and runs Japan's hospitals, clinics, dentists and pharmacies: the lists of places admitted to public health insurance, which print the opener (the person, or the corporation AND its president) and the manager of each place.
Eight Regional Bureaus of Health and Welfare (Ministry of Health, Labour and Welfare), spreadsheets renewed monthly, about 230,000 places: https://kouseikyoku.mhlw.go.jp . Public Data License 1.0 / Government of Japan Standard Terms of Use (any use, the source named): https://www.mhlw.go.jp/chosakuken/index.html
A corporation is one record for each name AND president, so two corporations of one name stay apart. Kept: name, town, postcode, kind, first day admitted, open or resting, people's names and roles. Not kept: street, telephone, number of beds or staff.
Prints counts only.   Usage: build_jpmed.py [test] [hokkaido|tohoku|kantoshinetsu|tokaihokuriku|kinki|chugokushikoku|shikoku|kyushu]"""
import collections, html, io, os, re, sys, unicodedata, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
H = "https://kouseikyoku.mhlw.go.jp"; st = collections.Counter(); by = collections.Counter()
PAGES = {"hokkaido": ("/hokkaido/gyomu/gyomu/hoken_kikan/code_ichiran.html", r"\.xlsx$", 9), "tohoku": ("/tohoku/gyomu/gyomu/hoken_kikan/itiran.html", r"shitei-touhoku-.*\.xlsx$", 9), "kantoshinetsu": ("/kantoshinetsu/chousa/shitei.html", r"/shitei_(ika|shika|shikaheisetsu|ikaheisetsu|yakkyoku)_[^/]*\.zip$", 5),
         "tokaihokuriku": ("/tokaihokuriku/newpage_00287.html", r"\.zip$", 6), "kinki": ("/kinki/tyousa/shinkishitei.html", r"kikanzentai[^/]*\.zip$", 6), "chugokushikoku": ("/chugokushikoku/chousaka/iryoukikanshitei.html", r"\.zip$", 3), "shikoku": ("/shikoku/gyomu/gyomu/hoken_kikan/shitei/index.html", r"\.zip$", 14), "kyushu": ("/kyushu/gyomu/gyomu/hoken_kikan/index_00006.html", r"\.zip$", 8)}
PREF = "北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県".split()
EN = "Hokkaido Aomori Iwate Miyagi Akita Yamagata Fukushima Ibaraki Tochigi Gunma Saitama Chiba Tokyo Kanagawa Niigata Toyama Ishikawa Fukui Yamanashi Nagano Gifu Shizuoka Aichi Mie Shiga Kyoto Osaka Hyogo Nara Wakayama Tottori Shimane Okayama Hiroshima Yamaguchi Tokushima Kagawa Ehime Kochi Fukuoka Saga Nagasaki Kumamoto Oita Miyazaki Kagoshima Okinawa".split()
SHORT = {(p[:-1] if p != "北海道" else p): i for i, p in enumerate(PREF)}; NAMEP = re.compile("|".join(sorted(SHORT, key=len, reverse=True)))
def sheets(b):   # rows of every sheet of a workbook, as {column: text}
    x = zipfile.ZipFile(io.BytesIO(b)); N = x.namelist(); ss = []
    if "xl/sharedStrings.xml" in N: ss = [html.unescape("".join(re.findall(r"<t[^>]*>([^<]*)</t>", re.sub(r"<rPh.*?</rPh>", "", s, flags=re.S)))) for s in re.findall(r"<si>(.*?)</si>", x.read("xl/sharedStrings.xml").decode("utf-8"), re.S)]
    for m in sorted(n for n in N if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
        t = x.read(m).decode("utf-8"); out = []
        for r in re.finditer(r"<row[^>]*>(.*?)</row>", t, re.S):
            d = {}
            for c in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', r.group(1), re.S):
                g = c.group(3) or ""; v = re.search(r"<v>([^<]*)</v>", g)
                s = ss[int(v.group(1))] if v and 't="s"' in c.group(2) else html.unescape(v.group(1)) if v else html.unescape("".join(re.findall(r"<t[^>]*>([^<]*)</t>", g)))
                if s.strip(): d[c.group(1)] = s.strip()
            if d: out.append(d)
        yield out
def books(b, name=""):
    if name.lower().endswith(".xlsx") or not zipfile.is_zipfile(io.BytesIO(b)): yield name, b; return
    z = zipfile.ZipFile(io.BytesIO(b))
    if "[Content_Types].xml" in z.namelist(): yield name, b; return
    for i in z.infolist():
        n = i.filename
        if not i.flag_bits & 0x800:
            try: n = n.encode("cp437").decode("cp932")
            except UnicodeError: pass
        if n.lower().endswith(".xlsx"): yield n, z.read(i)
        elif n.lower().endswith(".zip"): yield from books(z.read(i), n)
ERA = {"明": 1867, "大": 1911, "昭": 1925, "平": 1988, "令": 2018}
def day(s):
    m = re.match(r"([明大昭平令])\D*(\d+|元)[.年]\s*(\d+)[.月]\s*(\d+)", unicodedata.normalize("NFKC", s or "").replace(" ", "")); return f"{ERA[m.group(1)] + (1 if m.group(2) == '元' else int(m.group(2)))}-{int(m.group(3)):02d}-{int(m.group(4)):02d}" if m else None
sp = lambda s: " ".join(re.split(r"[\s　]+", unicodedata.normalize("NFKC", s or "").strip()))
TITLE = r"(代表理事組合長|代表理事理事長|代表理事会長|代表取締役社長|代表取締役会長|代表取締役|取締役社長|代表社員|代表理事|代表役員|代表清算人|組合長理事|理事長職務代行者|理事長|会長理事|組合長|取締役|業務執行社員|職務執行者|執行役員|総裁|管理者|学長|社長|会長|代表者|代表|市長|町長|村長|知事|区長|機構長|院長|所長|支部長|総長|理事)"
BODY = re.compile(r"法人|会社|組合|協会|財団|社団|独立行政|機構|連合会|共済|振興会|事業団|大学|大臣|県$|都$|府$|道$|市$|町$|村$|区$|日本赤十字|済生会|公社|センター|企業団|広域|国$|LLC|（株）|\(株\)|\(有\)|薬局$|病院$")
def opener(s):   # "医療法人 同仁会 理事長 菊田 一貫" -> corporation, title, person
    s = sp(s); m = re.match(r"(.+?)\s*" + TITLE + r"\s*(\S.*)$", s)
    if m and (BODY.search(m.group(1)) or len(m.group(1)) > 5): org, t, who = m.groups()
    elif BODY.search(s): org, t, who = s, None, None
    else: return None, None, s
    org = org.replace(" ", "") if not re.search(r"[A-Za-z]{3}", org) else org; org = re.sub(r"代表$", "", org); return org, t, who
def human(w): w = sp(w); return w if w and 2 <= len(w.replace(" ", "")) <= 14 and not re.search(r"\d|[()（）]|法人|会社|組合|センター", w) else None
PL = {}   # one place -> what is printed
TODO = [b for b in PAGES if b in ARGS] or list(PAGES)
for bureau in TODO:
    page, want, most = PAGES[bureau]; t = curl(H + page, 120).decode("utf-8", "replace"); L = list(dict.fromkeys(u for u in re.findall(r'href="([^"]+)"', t) if re.search(want, u)))[:most]; got = 0
    for u in L:
        for name, b in books(curl(u if u.startswith("http") else H + u, 300), u):
            fp = NAMEP.search(name.split("/")[-1]); num = re.match(r"(\d\d)\d", name.split("/")[-1])
            for rows in sheets(b):
                head = " ".join(v for r in rows[:6] for v in r.values())
                if "コード内容別" not in head: st["sheets of another kind"] += 1; continue
                kind = "Pharmacy" if "薬局" in head[:120] else "Dentist" if "歯科" in head[:120] else "Doctor"; pm = re.search(r"\[(\S{2,4}[都道府県])\]", head); p = PREF.index(pm.group(1)) if pm and pm.group(1) in PREF else SHORT[fp.group(0)] if fp else int(num.group(1)) - 1 if num and 1 <= int(num.group(1)) <= 47 else 0 if bureau == "hokkaido" else None
                md = re.search(r"令和\s*(\d+)年\s*(\d+)月", unicodedata.normalize("NFKC", head)); as_of = f"{2018 + int(md.group(1))}-{int(md.group(2)):02d}" if md else None; cur = None
                for r in rows:
                    pm = re.search(r"\[(\S{2,4}[都道府県])\]", r.get("B", "") + r.get("A", ""))
                    if pm and pm.group(1) in PREF: p = PREF.index(pm.group(1))
                    if re.fullmatch(r"\d+", r.get("A", "")) and r.get("C") and r.get("F"):
                        code = re.sub(r"\D", "", unicodedata.normalize("NFKC", r.get("B", ""))); k = (p, kind, code); z = re.search(r"(\d{3})\D?(\d{4})(.*)", unicodedata.normalize("NFKC", r.get("D", ""))); cur = None; st["places read"] += 1
                        if k in PL and (PL[k]["as"] or "") >= (as_of or ""): continue
                        town = re.match(r"\s*((?:北海道|\S{2,3}[都府県])?\s*(?:\S{1,6}郡)?\S{1,7}?[市区町村](?:\S{1,4}区)?)", z.group(3)) if z else None
                        cur = PL[k] = {"n": sp(r["C"]), "z": f"{z.group(1)}-{z.group(2)}" if z else None, "t": town.group(1) if town else None, "o": r["F"], "m": r.get("G"), "d": day(r.get("H")), "j": r.get("J", ""), "live": True, "as": as_of}; got += 1
                    elif cur is not None and re.search("休止", r.get("J", "")): cur["live"] = False
    by[bureau] = got; print(bureau, "files", len(L), "places", got, flush=True)
W = writer("jpmed-v1"); OR, seen = {}, set(); URL = H; KIND = {"病院": "Hospital", "診療所": "Clinic", "薬局": "Pharmacy"}
for (p, kind, code), x in PL.items():
    org, title, who = opener(x["o"]); who, boss = human(who), human(x["m"]); pref = EN[p] if p is not None else None; ev = no({"src": "jp-mhlw-insured-places", "as_of": x["as"], "seen": DAY, "url": URL}); b = company_bid("JP-MED", f"{p}|{kind}|{code}")
    what = "Pharmacy" if kind == "Pharmacy" else "Dental clinic" if kind == "Dentist" and "病院" not in x["j"] else "Hospital" if "病院" in x["j"] else "Clinic"; key = "|".join(sorted(norm(who) or [who.replace(" ", "")])) if who else None
    W.put("entities", b, no({"bid": b, "kind": "company" if not org else "establishment", "one_person": True if not org else None, "name": x["n"], "country": "JP", "region": pref, "city": x["t"], "postcode": x["z"], "activity": what + " admitted to public health insurance", "status": "Active" if x["live"] else "Resting", "first_seen": x["d"], "ev": ev})); st["places"] += 1; st["places, " + what] += 1
    if org:
        o = OR.setdefault((org, key or f"@{p}"), {"n": 0, "p": set(), "who": who, "t": title, "as": x["as"]}); o["n"] += 1; o["p"].add(p); a = company_bid("JP-MED-OPENER", f"{org}|{key or f'@{p}'}"); st["places run by a corporation or public body"] += 1
        link(W, {"from": a, "to": b, "type": "branch_parent_of", "role": "Opened and runs the place", "status": "active", "basis": "source_states", "conf": 0.9, "method": "name+president" if key else "name+prefecture", "ev": ev})
    elif who: i = person_bid(f"JP-MED-LOCAL:{p}|{kind}|{code}|{who}"); W.put("entities", i, {"bid": i, "kind": "person", "name": who, "country": "JP", "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "controls", "role": "Owner (opened the practice)", "status": "active", "as_of": x["as"], "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev}); st["practices with a named owner"] += 1; seen.add(i)
    if boss and (org or boss != who): i = person_bid(f"JP-MED-LOCAL:{p}|{kind}|{code}|{boss}"); i in seen or W.put("entities", i, {"bid": i, "kind": "person", "name": boss, "country": "JP", "method": "unresolved_local"}); link(W, {"from": i, "to": b, "type": "officer_of", "role": "Manager of the place, answerable by law", "status": "active", "as_of": x["as"], "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev}); st["places with a named manager who is not the opener"] += 1
for (org, k), o in OR.items():
    a = company_bid("JP-MED-OPENER", f"{org}|{k}"); ev = no({"src": "jp-mhlw-insured-places", "as_of": o["as"], "seen": DAY, "url": URL}); one = next(iter(o["p"])) if len(o["p"]) == 1 else None
    W.put("entities", a, no({"bid": a, "kind": "company", "name": org, "country": "JP", "region": EN[one] if one is not None else None, "activity": f"Runs {o['n']} hospital{'s' if o['n'] > 1 else ''}, clinic{'s' if o['n'] > 1 else ''} or pharmac{'ies' if o['n'] > 1 else 'y'} admitted to public health insurance", "identity": "unresolved", "ev": ev})); st["corporations and public bodies"] += 1
    if o["who"]:
        i = person_bid(f"JP-MED-OPENER:{org}|{k}"); W.put("entities", i, {"bid": i, "kind": "person", "name": o["who"], "country": "JP", "method": "unresolved_local"}); st["corporations with a named president or representative"] += 1
        link(W, {"from": i, "to": a, "type": "officer_of", "role": "Representative" + (f" ({o['t']})" if o["t"] else ""), "status": "active", "as_of": o["as"], "basis": "source_states", "conf": 0.9, "method": "unresolved_local", "ev": ev})
if not TEST and (len(TODO) < 8 or st["places"] < 150_000 or min(by.values()) < 3000): raise SystemExit(f"too few places read {dict(by)}: nothing written")
W.close({**st, "by bureau": dict(by)})
