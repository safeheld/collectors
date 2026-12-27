"""krreps-v1: the representative of Korean companies, gathered from every official list on the State's open data portal that prints a business and its representative side by side: defence bidders, electricians, cooperatives, certified small firms, factories, licensed trades, province by province.
Ministry of the Interior and Safety, https://www.data.go.kr . Each list's own page is read again on every run and used only when it says "no restriction on use" or "source named" (type 1, commercial use allowed). The lists to read: krreps_sets.json beside this file (made by tools/kr_crawl.py).
Kept: business, its number where printed, province and town, trade, representative. Not kept: street, telephone, e-mail. A business without a number is one record for each name AND representative; where another list prints the number of the same two, it takes that number and meets the employers' register.
Prints counts only.   Usage: build_krreps.py [test] [how many lists]"""
import collections, csv, html, io, json, os, re, subprocess, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import readkit; from readkit import *
st = collections.Counter(); S = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "krreps_sets.json"), encoding="utf-8")); most = int(ARGS[0]) if ARGS else None; S = S[:most] if most else S
def get(u, page):   # the site drops about half of all connections
    for t in range(14):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "600", "-A", readkit.UA, "-e", page, u], capture_output=True)
        if r.returncode == 0 and r.stdout: return r.stdout
        time.sleep(1.5 * (t + 1))
    return None
OK = re.compile(r"이용허락범위 (제한 없음|공공저작물 : 출처표시 \(제 ?1유형\))")
NAME = re.compile(r"^(업체명|업체|상호|상호명|상호\(법인\)명|회사명|기업명|기업체명|법인명|법인명칭|법인\(기업명\)|법인또는상호|상호\(명칭\)|업소명|사업장명|협동조합명|조합명|단체명|기관명|제공기관_명|판매소명|마을기업명|상호\(업체명\)|업체명\(상호\)|업체\(상호\)명|상호또는법인명|시설명|상호\(법인명\)|법인\(업체\)명|명칭)$"); REP = re.compile(r"^(대표자|대표자명|대표|대표명|대표자 ?성명|대표자 명|법인대표자명|대표자\(성명\)|대표이사|대표자이름|성명\(대표자\)|대표자\(명\)|대표자 이름)$")
NUM = re.compile(r"^(사업자등록번호|사업자번호|사업등록번호|사업자 등록번호|사업자등록번호\(.*)$"); ADR = re.compile(r"주소|소재지"); ACT = re.compile(r"^(업종|업종명|주생산품|생산품|주요생산품명|영업내용|주업종|등록분야|업종명\(11차\)|주요사업|업태)$"); AREA = re.compile(r"^(시도|시도명|시군구명|지역|광역시도명|관할)$")
PROV = {"서울": "Seoul", "부산": "Busan", "대구": "Daegu", "인천": "Incheon", "광주": "Gwangju", "대전": "Daejeon", "울산": "Ulsan", "세종": "Sejong", "경기": "Gyeonggi", "강원": "Gangwon", "충북": "North Chungcheong", "충청북": "North Chungcheong", "충남": "South Chungcheong", "충청남": "South Chungcheong", "전북": "North Jeolla", "전라북": "North Jeolla", "전남": "South Jeolla", "전라남": "South Jeolla", "경북": "North Gyeongsang", "경상북": "North Gyeongsang", "경남": "South Gyeongsang", "경상남": "South Gyeongsang", "제주": "Jeju"}
place = lambda a: (lambda w: (next((v for k, v in PROV.items() if w and w[0].startswith(k)), None), next((x for x in w[1:3] if re.search(r"[시군구]$", x)), None)))(clean(a).split())
key = lambda n: re.sub(r"주식회사|유한회사|유한책임회사|합자회사|합명회사|농업회사법인|농업회사|영농조합법인|재단법인|사단법인|사회복지법인|\((주|유|합|재|사|복|영|농)\)|㈜|[\s().,·\-_]", "", n)
CORP = re.compile(r"주식회사|유한회사|유한책임회사|합자회사|합명회사|\((주|유|합|재|사)\)|㈜|법인|조합|협회|재단|공사$|공단$")
def table(b):
    if b[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(b)); L = [n for n in z.infolist() if n.filename.lower().endswith(".csv")]
        if not L: return None
        b = z.read(max(L, key=lambda n: n.file_size))
    if b[:15].lstrip().lower().startswith((b"<!doctype", b"<html")): return None
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode("cp949", "replace")
    return csv.reader(io.StringIO(t))
def one(d):
    page = f"https://www.data.go.kr/data/{d['id']}/fileData.do"; h = get(page, page)
    if not h: return d, "page not reached", []
    h = h.decode("utf-8", "replace"); p = " ".join(html.unescape(re.sub("<[^>]+>", " ", re.sub(r"<script.*?</script>", "", h, flags=re.S))).split()).replace("이용허락범위 이용허락범위", "이용허락범위")
    if not OK.search(p) or re.search(r"이용허락범위 공공저작물[^)]*제 ?[234]유형", p): return d, "licence does not allow it", []
    m = re.search(rf"fn_fileDataDown\('{d['id']}',\s*'(uddi:[\w-]+)'", h)
    if not m: return d, "no file on the portal itself", []
    j = get(f"https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?publicDataPk={d['id']}&publicDataDetailPk={m.group(1)}&fileDetailSn=1", page); a = re.search(rb"FILE_\d+", j or b"")
    b = a and get(f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={a.group(0).decode()}&fileDetailSn=1&insertDataPrcus=N", page)
    if not b: return d, "file not reached", []
    R = table(b)
    if not R: return d, "not a table", []
    H = [clean(x).lstrip("\ufeff") for x in next(R, [])]; ix = lambda rx: next((i for i, x in enumerate(H) if rx.search(x)), None); n, r = ix(NAME), ix(REP); no_, ad, ac, ar = ix(NUM), ix(ADR), ix(ACT), ix(AREA)
    if n is None or r is None: return d, "no business or no representative among its columns", []
    dm = re.search(r"수정일 (\d{4}-\d\d-\d\d)", p); g = lambda x, i: clean(x[i]) if i is not None and i < len(x) else ""
    return d, dm.group(1) if dm else DAY, [(g(x, n), g(x, r), re.sub(r"\D", "", g(x, no_)), g(x, ad) or g(x, ar), g(x, ac)) for x in R if len(x) > max(n, r)]
B, BR = {}, {}; why = collections.Counter()
with ThreadPoolExecutor(6) as ex:
    for d, day, rows in ex.map(one, S):
        st["lists"] += 1
        if not rows: why[day] += 1; continue
        st["lists used"] += 1; title = clean(d.get("t")); local = place(re.sub(r"[_].*", "", title))
        for nm, who, b, ad, ac in rows:
            st["rows"] += 1; W_ = [w for w in re.split(r"\s*[,/·ㆍ]\s*|\s+외\s*\d*\s*인?명?$", re.sub(r"\(.*?\)|대표이사|대표", "", who)) if w][:3]; W_ = [w for w in (clean(x) for x in W_) if re.fullmatch(r"[가-힣]{2,5}|[가-힣]{1,2} [가-힣]{1,3}", w) or re.fullmatch(r"[A-Za-z][A-Za-z .'-]{4,40}", w) and " " in w]
            if len(nm) < 2 or re.search(r"[*○●]", nm) or not W_: st["no usable name (hidden, or not a person's)"] += 1; continue
            if nm.replace(" ", "") == W_[0].replace(" ", ""): st["trades in his own name"] += 1; continue
            k = (key(nm) or nm, "".join(W_[0].split())); pv, tw = place(ad)
            if not pv and local[0]: pv, tw = local
            if len(b) == 10: BR.setdefault(k, collections.Counter())[b] += 1
            else: b = ""
            o = B.setdefault((b or None, k), {"n": nm, "w": {}, "pv": pv, "t": tw, "ac": ac[:80], "d": day, "u": d["id"]}); o["pv"] = o["pv"] or pv; o["t"] = o["t"] or tw; o["ac"] = o["ac"] or ac[:80]; o["d"] = max(o["d"], day); o["u"] = d["id"] if o["d"] == day else o["u"]
            for w in W_: o["w"][w] = 1
print("not used", dict(why), flush=True)
M = {}
for (b, k), o in B.items():
    if not b and k in BR and len(BR[k]) == 1: b = next(iter(BR[k])); st["number found in another list"] += 1
    z = M.setdefault(b or k, o)
    if z is not o: z["w"].update(o["w"]); z["pv"] = z["pv"] or o["pv"]; z["t"] = z["t"] or o["t"]; z["ac"] = z["ac"] or o["ac"]
W = writer("krreps-v1"); nums = sum(isinstance(i, str) for i in M)
for i, o in M.items():
    num = isinstance(i, str); b = company_bid("KR-BRN", i) if num else company_bid("KR-NAME-REP", "|".join(i)); ev = {"src": "kr-official-lists", "as_of": o["d"], "seen": DAY, "url": f"https://www.data.go.kr/data/{o['u']}/fileData.do"}
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "ids": [f"KR-BRN:{i}"] if num else None, "country": "KR", "region": o["pv"], "city": o["t"], "activity": o["ac"] or None, "identity": None if num else "unresolved", "ev": ev})); num and W.put("ids", b, {"id": f"KR-BRN:{i}", "bid": b, "method": "official_id"}); st["businesses"] += 1; st["with a company form in the name"] += bool(CORP.search(o["n"]))
    for w in list(o["w"])[:6]:
        x = person_bid(f"KR-REP:{i if num else '|'.join(i)}|{''.join(w.split())}"); W.put("entities", x, {"bid": x, "kind": "person", "name": w, "method": "unresolved_local"}); link(W, {"from": x, "to": b, "type": "officer_of", "role": "Representative", "as_of": o["d"], "status": "active", "basis": "source_states", "conf": 0.8 if num else 0.7, "method": "unresolved_local", "ev": ev}); st["representatives"] += 1
st["with a business number"] = nums
if not TEST and st["businesses"] < 150_000: raise SystemExit("too few businesses read: nothing written")
W.close(dict(st))
