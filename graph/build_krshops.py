"""krshops-v1: every shop, restaurant, clinic, workshop, school and office trading in South Korea, from the state register of shops (Small Enterprise and Market Service, https://www.data.go.kr/data/15083033/fileData.do, whole file, renewed every quarter, no account).
Licence on the page: no restriction on use ("이용허락범위 제한 없음"). The register holds only places that are trading; it prints no business number, no owner and no opening day, so each record carries the register's own shop number and stays `unresolved` until a register with numbers confirms the firm.
Kept: name, branch, trade, province, city, postcode, building address (floor and door left out; none at all for guest houses, which are often homes). Left out: a name that is only a person's name. Prints counts only.   Usage: build_krshops.py [test] [file.zip]"""
import collections, csv, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import readkit
P = "15083033"; PAGE = f"https://www.data.go.kr/data/{P}/fileData.do"; st = collections.Counter(); by = collections.Counter(); act = collections.Counter(); F = next((a for a in ARGS if a.endswith(".zip")), None)
SUR, SY1, SY2 = "김이박정최조강장윤임신유한오전서황안권송홍양고손문배백노허남심주하구곽차성우진민나류지엄원변방채천현공함여염석추도소마설선길연위기명왕반표금옥인맹라육모제탁국어경은편용예사봉복태목부가빈계동두형음피호감온", "지정영은성현민경재수미진혜상승동선종윤태유주희준소명용기인병세연창다대보효순원형예서광우하한도호나아석규해시채남찬가문철홍옥신근금건봉화일강덕이숙송두슬춘장범제애의중양복길자향충혁학여관귀만오계운환무필완치요부설국흥초고훈새천익헌단웅안리점권택솔사청교휘삼갑구응난회노행임라언래낙평득백", "영희진현정호경연수민주숙원훈미선우은준석아환성지철화혜규순윤자기옥욱식용재빈일나혁애리형근섭인라태란림하이열범구찬남서웅한운균국상종덕홍헌람임승완만복중길명권배택린래신동엽실름관모비오문봉필학솔슬곤령건례향광창천대안조표제익도교심휘예해언겸록유랑효후별련채율춘회양의분룡삼금목락묵무렬산송두보탁솜늘협백녀돈걸득소갑강행온울롱흠세로"   # the syllables that make up family names and given names, from 2.2 million owners on the seller list
isname = lambda x: len(x) == 3 and x[0] in SUR and x[1] in SY1 and x[2] in SY2   # a three-syllable personal name
def get(u, to=None):   # the site drops connections now and then
    for t in range(12):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "1500", "-A", readkit.UA, "-e", PAGE, *(["-o", to] if to else []), u], capture_output=True)
        if r.returncode == 0 and (to or r.stdout): return r.stdout
        time.sleep(4 * (t + 1))
    raise SystemExit("not reachable, nothing written: " + u[:100])
h = get(PAGE).decode("utf-8", "replace") if not F else ""; ed = re.search(r"상가\(상권\)정보_(\d{4})(\d\d)(\d\d)", h)
if not F:
    if "이용허락범위 제한 없음" not in h: raise SystemExit("the licence line has changed: nothing written")
    d = re.search(rf"fn_fileDataDown\('{P}',\s*'(uddi:[\w-]+)'", h).group(1); a = re.search(r"FILE_\d+", get(f"https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?publicDataPk={P}&publicDataDetailPk={d}&fileDetailSn=1").decode()).group(0)
    F = "/tmp/krshops.zip"; get(f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={a}&fileDetailSn=1&insertDataPrcus=N", F)
W = writer("krshops-v1"); z = zipfile.ZipFile(F); L = [i for i in z.infolist() if i.filename.lower().endswith(".csv")]; seen = set(); q = re.search(r"_(\d{4})(\d\d)\.csv$", L[0].filename); as_of = f"{q[1]}-{q[2]}" if q else None
if len(L) < 16: raise SystemExit("some provinces are missing: nothing written")
for f in L:
    for r in csv.DictReader(io.TextIOWrapper(z.open(f), "utf-8-sig", errors="replace", newline="")):
        st["shops read"] += 1; i = clean(r["상가업소번호"]); nm = clean(r["상호명"]).strip(" .,-*"); br = clean(r["지점명"]); bare = re.sub(r"\s", "", nm)
        if not i or i in seen: st["no number, or twice"] += 1; continue
        seen.add(i)
        if len(nm) < 2 or not re.search(r"[^\W\d_]", nm): st["no usable name"] += 1; continue
        if isname(bare) and not br: st["a person's bare name, left out"] += 1; continue
        b = company_bid("KR-SHOP", i); home = re.search(r"펜션|민박|하숙|게스트", r["상권업종소분류명"] or "")
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm if not br or br in nm else f"{nm} {br}", "ids": [f"KR-SHOP:{i}"], "country": "KR", "status": "Trading (state register of shops)", "status_as_of": as_of, "region": clean(r["시도명"]), "city": clean(r["시군구명"]), "postcode": None if home else clean(r["신우편번호"]) or None, "address": None if home else clean(r["도로명주소"]) or clean(r["지번주소"]) or None,
            "activity": clean(r["표준산업분류명"]) or clean(r["상권업종소분류명"]), "activity_code": clean(r["표준산업분류코드"]) or None, "identity": "unresolved", "ev": {"src": "kr-semas-shops", "as_of": as_of, "seen": DAY, "url": PAGE}}))
        W.put("ids", b, {"id": f"KR-SHOP:{i}", "bid": b, "method": "official_id"}); st["businesses"] += 1; st["branches"] += bool(br); by[clean(r["시도명"])] += 1; act[clean(r["상권업종대분류명"])] += 1
print("as of", as_of, by.most_common(), act.most_common(), flush=True)
if not TEST and st["businesses"] < 1_800_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({**dict(st), "as_of": as_of})
