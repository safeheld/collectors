"""krsell-v1: every one-person business in South Korea that has declared an online or mail-order trade, with its owner. Source: Fair Trade Commission, open data, renewed weekly (https://www.data.go.kr/data/15083251/fileData.do, one file a district at
https://www.ftc.go.kr/www/selectBizCommOpenList.do?key=255); licence on the page: no restriction on use ("이용허락범위 제한 없음"). The corporations of the same files are in reg6-v1 already and are left out here.
Kept: trading name, ten-digit business number, trading or closed, day it declared, what it sells, own website, city and district, and the owner the list names. Not kept: street (the Commission masks it), telephone, e-mail. A business that trades under its owner's bare name is left out.
One business declared in several districts is one record: the live and newest entry speaks. Prints counts only.   Usage: build_krsell.py [test] [folder with files already read]"""
import collections, csv, gzip, io, json, os, random, re, subprocess, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import readkit
B = "https://www.ftc.go.kr/www/"; PAGE = B + "selectBizCommOpenList.do?key=255"; URL = "https://www.data.go.kr/data/15083251/fileData.do"; st = collections.Counter(); by = collections.Counter(); D = next(iter(ARGS), "/tmp/krsell"); os.makedirs(D, exist_ok=True)
P = "6110000 서울특별시,6130000 전남광주통합특별시,6260000 부산광역시,6270000 대구광역시,6280000 인천광역시,6290000 광주광역시,6300000 대전광역시,6310000 울산광역시,6410000 경기도,6430000 충청북도,6440000 충청남도,6460000 전라남도,6470000 경상북도,6480000 경상남도,6500000 제주특별자치도,6530000 강원특별자치도,6540000 전북특별자치도,5690000 세종특별자치시"
STATE = {"정상영업": "active", "영업재개": "active", "타시군구전입": "active", "휴업처리": "suspended trading", "폐업처리": "closed", "직권말소": "struck off by the authority", "직권취소": "registration cancelled by the authority"}
MALL = re.compile(r"(?:^|\.)(?:naver|coupang|11st|gmarket|auction|interpark|kakao|daum|instagram|facebook|youtube|tistory|cafe24|smartstore|google|apple|wemakeprice|tmon|ssg|lotteon|imweb|modoo|shopee|amazon|qoo10|ebay|blogspot|wordpress|wixsite|github|notion|linktr|band|domeggook|idus|aliexpress|zigzag|ably|a-bly|sixshop|godomall|creatorlink)\.[a-z.]+$")
def site(w):   # the firm's own web address, not its stall on a marketplace
    for m in re.finditer(r"(?:https?://)?((?:[a-z0-9\-]+\.)+[a-z]{2,12})(?=[/\s:,;?]|$)", (w or "").lower()):
        d = re.sub(r"^www\.", "", m[1])
        if not MALL.search("." + d) and not re.fullmatch(r"[\d.]+", d): return d
g = lambda r, k: (lambda v: "" if v in ("null", "N/A", "-") else v)(clean(r.get(k)).replace("^", ","))
def slim(b, prov, area, out):   # keep of one district's file only what the record needs
    u8 = "사업자등록번호".encode() in b[:2000]
    if not u8 and "사업자등록번호".encode("cp949") not in b[:2000]: return False
    with gzip.open(out + ".part", "wt", encoding="utf-8", compresslevel=4) as f:
        for r in csv.DictReader(io.TextIOWrapper(io.BytesIO(b), "utf-8-sig" if u8 else "cp949", errors="replace", newline="")):
            i = re.sub(r"\D", "", r.get("사업자등록번호") or ""); s = g(r, "업소상태"); corp = (r.get("법인여부") or "").strip() == "법인"
            if corp or len(i) != 10 or s not in STATE: f.write(json.dumps([0, "c" if corp else "b"]) + "\n"); continue
            f.write(json.dumps([i, g(r, "상호"), g(r, "대표자명"), s, g(r, "신고일자"), site(g(r, "인터넷도메인")), g(r, "취급품목")[:120], prov, area], ensure_ascii=False) + "\n")
    os.rename(out + ".part", out); return True
def batch(L):   # several files over one connection: opening one takes this site ten seconds and often fails
    conf = "".join(f'url = "{B}downloadBizComm.do?{urllib.parse.urlencode({"atchFileUrl": "dataopen", "atchFileNm": n})}"\noutput = "{o}.raw"\n' for n, p, a, o in L)
    r = subprocess.run(["curl", "-sSL", "--fail", "-m", "900", "-A", readkit.UA, "-e", PAGE, "-w", "%{urlnum} %{exitcode} %{http_code}\\n", "-K", "-"], input=conf.encode(), capture_output=True).stdout.decode()
    whole = {int(x.split()[0]) for x in r.splitlines() if x.split()[1:] == ["0", "200"]}   # a file that broke off half way is read again
    for j, (n, p, a, o) in enumerate(L):
        if j in whole: slim(open(o + ".raw", "rb").read(), p, a, o)
        if os.path.exists(o + ".raw"): os.unlink(o + ".raw")
todo, prov = [], [x.split() for x in P.split(",")]
for t in range(25):   # the list of districts of each province
    left = [c for c, p in prov if not os.path.exists(f"{D}/{c}.json")]; a = []
    if not left: break
    for c in left: a += [*(["--next"] if a else []), "-sSf", "-m", "60", "-A", readkit.UA, "-e", PAGE, "-d", f"bestAreaInstCd=2&upAreaInstCd={c}", "-o", f"{D}/{c}.json", B + "ajaxInstOrgnztList.do"]
    subprocess.run(["curl", *a], capture_output=True)
else: raise SystemExit("the list of districts does not open: nothing written")
for c, p in prov:
    J = json.load(open(f"{D}/{c}.json")); todo += [(f"통신판매사업자_{p}.csv" if x["areaNm"] == p else f"통신판매사업자_{p}_{x['areaNm']}.csv", p, x["areaNm"], f"{D}/{x['areaInstCd']}.jl.gz") for x in J] or [(f"통신판매사업자_ALL_{p} 전체.csv", p, "", f"{D}/{c}.jl.gz")]
for t in range(60):
    left = [x for x in todo if not os.path.exists(x[3])]
    if not left: break
    if t % 5 == 0: print("districts", len(todo), "left", len(left), flush=True)
    batch(left[:12] if t % 3 else random.sample(left, min(12, len(left))))
files = [x[3] for x in todo if os.path.exists(x[3])]; bad = [x[0] for x in todo if not os.path.exists(x[3])]; print("not read", bad[:5], flush=True)
if len(bad) > 3: raise SystemExit(f"{len(bad)} districts not read: nothing written")
rows = lambda: (json.loads(l) for f in files for l in gzip.open(f, "rt", encoding="utf-8")); best = {}; reps = collections.Counter()
for n, r in enumerate(rows()):   # which entry speaks for each business: a live one before a closed one, then the newest
    st["declarations"] += 1
    if not r[0]: st["corporations, in reg6-v1" if r[1] == "c" else "broken lines"] += 1; continue
    d = int(r[4]) if re.fullmatch(r"(19|20)\d{6}", r[4]) else 0; k = (STATE[r[3]] == "active") << 80 | d << 40 | n; i = int(r[0]); reps[r[2]] += 1
    if k > best.get(i, -1): best[i] = k
win = bytearray(st["declarations"]); 
for k in best.values(): win[k & (1 << 40) - 1] = 1
W = writer("krsell-v1"); ev = {"src": "kr-ftc", "seen": DAY, "url": URL}
for n, r in enumerate(rows()):
    if not win[n]: continue
    i, nm, p, s, d, w, sells, prov, area = r; st["one-person businesses in the lists"] += 1; bare = re.sub(r"\s|\(.*?\)", "", nm)
    if len(nm) < 2 or not re.search(r"[^\W\d_]", nm): st["no usable name"] += 1; continue
    if bare == re.sub(r"\s", "", p) or re.fullmatch(r"[가-힣]{2,4}", bare) and reps[bare] >= 2: st["trades under a person's bare name, left out"] += 1; continue
    b = company_bid("KR-BRN", i); live = STATE[s] == "active"
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True, "name": nm, "ids": [f"KR-BRN:{i}"], "country": "KR", "legal_form": "One-person business", "status": STATE[s], "region": prov, "city": area or None, "website": w if live else None, "sells": sells or None if live else None, "seller_since": f"{d[:4]}-{d[4:6]}-{d[6:]}" if re.fullmatch(r"(19|20)\d{6}", d) else None, "ev": ev}))
    W.put("ids", b, {"id": f"KR-BRN:{i}", "bid": b, "method": "official_id"}); st["businesses"] += 1; st["trading"] += live; st["with an own website"] += bool(w and live); by[prov] += 1
    q = clean(re.sub(r"[(（].*?[)）]|외 ?\d+ ?[인명]?", "", p).split(",")[0])
    if not re.fullmatch(r"[가-힣]{2,5}|[A-Za-z][A-Za-z .\-']{4,50}", q): st["owner's name not usable"] += 1; continue
    x = person_bid(f"KR-PERSON-LOCAL:{i}|{q}"); W.put("entities", x, no({"bid": x, "kind": "person", "name": q.title() if q.isupper() else q, "method": "unresolved_local"}))
    link(W, {"type": "officer_of", "from": x, "to": b, "role": "Owner (one-person business)", "status": "active" if live else "ended", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev}); st["owners named"] += 1
print(by.most_common(8), flush=True)
if not TEST and st["businesses"] < 1_000_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
