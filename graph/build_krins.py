"""krins-v1: every business in South Korea that insures staff for work accidents or unemployment: companies, organisations and one-person businesses, each with its full ten-digit business number. Source: Korea Workers' Compensation and Welfare Service (https://www.data.go.kr/data/15002150/fileData.do), whole file, renewed once a year,
no account; licence on the page: no restriction on use ("이용허락범위 제한 없음"). It is the only open list with the full number of every employer, so it ties krnps-v1 (six digits) and reg6-v1 / krsell-v1 (sellers) together. It names no directors.
One record a business number: name of its largest standing workplace, trade, staff, number of workplaces, since when insured, province and city; street address only for companies. Building sites are counted, not named. Left out: one-person businesses that go by a person's name only; a person's name in brackets is cut off.
Prints counts only.   Usage: build_krins.py [test] [file.zip]"""
import collections, csv, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import readkit
P = "15002150"; PAGE = f"https://www.data.go.kr/data/{P}/fileData.do"; st = collections.Counter(); by = collections.Counter(); F = next((a for a in ARGS if a.endswith(".zip")), None)
SUR, SY1, SY2 = "김이박정최조강장윤임신유한오전서황안권송홍양고손문배백노허남심주하구곽차성우진민나류지엄원변방채천현공함여염석추도소마설선길연위기명왕반표금옥인맹라육모제탁국어경은편용예사봉복태목부가빈계동두형음피호감온", "지정영은성현민경재수미진혜상승동선종윤태유주희준소명용기인병세연창다대보효순원형예서광우하한도호나아석규해시채남찬가문철홍옥신근금건봉화일강덕이숙송두슬춘장범제애의중양복길자향충혁학여관귀만오계운환무필완치요부설국흥초고훈새천익헌단웅안리점권택솔사청교휘삼갑구응난회노행임라언래낙평득백", "영희진현정호경연수민주숙원훈미선우은준석아환성지철화혜규순윤자기옥욱식용재빈일나혁애리형근섭인라태란림하이열범구찬남서웅한운균국상종덕홍헌람임승완만복중길명권배택린래신동엽실름관모비오문봉필학솔슬곤령건례향광창천대안조표제익도교심휘예해언겸록유랑효후별련채율춘회양의분룡삼금목락묵무렬산송두보탁솜늘협백녀돈걸득소갑강행온울롱흠세로"   # the syllables that make up family names and given names, from 2.2 million owners on the seller list
isname = lambda x: len(x) == 3 and x[0] in SUR and x[1] in SY1 and x[2] in SY2   # a three-syllable personal name
def get(u, to=None):   # the site drops connections now and then
    for t in range(12):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "1500", "-A", readkit.UA, "-e", PAGE, *(["-o", to] if to else []), u], capture_output=True)
        if r.returncode == 0 and (to or r.stdout): return r.stdout
        time.sleep(4 * (t + 1))
    raise SystemExit("not reachable, nothing written: " + u[:100])
if not F:
    h = get(PAGE).decode("utf-8", "replace")
    if "이용허락범위 제한 없음" not in h: raise SystemExit("the licence line has changed: nothing written")
    as_of = re.search(r"가입 현황_(\d{4})(\d\d)(\d\d)", h); d = re.search(rf"fn_fileDataDown\('{P}',\s*'(uddi:[\w-]+)'", h).group(1); a = re.search(r"FILE_\d+", get(f"https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?publicDataPk={P}&publicDataDetailPk={d}&fileDetailSn=1").decode()).group(0)
    F = "/tmp/krins.zip"; get(f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={a}&fileDetailSn=1&insertDataPrcus=N", F); as_of = "-".join(as_of.groups()) if as_of else None
else: as_of = None
num = lambda x: int(float(x.replace(",", ""))) if re.fullmatch(r"[\d,]+(\.\d+)?", (x or "").strip()) else 0; day = lambda x: x if re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", x or "") else None
PROV = {"서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시", "인천": "인천광역시", "광주": "광주광역시", "대전": "대전광역시", "울산": "울산광역시", "세종": "세종특별자치시", "경기": "경기도", "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도", "전북": "전북특별자치도", "전남": "전라남도", "경북": "경상북도", "경남": "경상남도", "제주": "제주특별자치도"}
X = {}
for i in sorted(zipfile.ZipFile(F).infolist(), key=lambda x: x.filename):
    if i.file_size < 10**6: continue
    q = re.search(r"_(20\d\d)(\d\d)(\d\d)", i.filename); as_of = "-".join(q.groups()) if q else as_of
    z = zipfile.ZipFile(F); head = z.open(i).read(600); enc = "utf-8-sig" if head[:3] == b"\xef\xbb\xbf" else "cp949"; rd = csv.reader(io.TextIOWrapper(z.open(i), enc, errors="replace", newline="")); ix = {k.strip(): n for n, k in enumerate(next(rd))}   # one of the three parts is written in the older Korean encoding
    if not {"사업장명", "사업자등록번호", "산재보험 상시근로자수"} <= set(ix): raise SystemExit("the columns have changed: nothing written")
    for r in rd:
        g = lambda k: r[ix[k]].strip() if ix[k] < len(r) else ""; st["workplaces read"] += 1; b = re.sub(r"\D", "", g("사업자등록번호")); nm = clean(g("사업장명"))
        if len(b) != 10: st["no business number"] += 1; continue
        k1, k2 = g("산재보험 사업구분"), g("고용보험 사업구분"); site = "유기" in k1 or "유기" in k2 and "계속" not in k1; n = max(num(g("산재보험 상시근로자수")), num(g("고용보험 상시근로자수"))); d = min(filter(None, (day(g("산재보험 성립일자")), day(g("고용보험 성립일자")))), default=None)
        act = clean(g("고용보험 업종명(제11차)") or g("고용보험 업종명")); o = X.get(int(b)); rank = (not site, n)
        if o is None: X[int(b)] = [rank, nm, act, clean(g("사업장주소")), g("사업장우편번호"), 0 if site else n, not site, site, d]
        else:
            if rank > o[0]: o[0], o[1], o[3], o[4] = rank, nm, clean(g("사업장주소")), g("사업장우편번호"); o[2] = act or o[2]
            o[5] += 0 if site else n; o[6] += not site; o[7] += site; o[8] = min(filter(None, (o[8], d)), default=None)
W = writer("krins-v1"); ev = {"src": "kr-comwel-employers", "as_of": as_of, "seen": DAY, "url": PAGE}
for i, (rank, nm, act, ad, pc, staff, places, sites, since) in X.items():
    i = f"{i:010d}"; mid = int(i[3:5]); corp = 81 <= mid <= 88; org = mid in (80, 89); one = not corp and not org
    if one:
        nm = clean(re.sub(r"[(（]\s*([가-힣]{2,4})\s*[)）]", lambda m: "" if isname(m[1]) else m[0], nm)); bare = re.sub(r"\s|[(（].*?[)）]", "", nm)
        if isname(bare): st["one-person businesses under a person's bare name, left out"] += 1; continue
    if len(nm) < 2 or not re.search(r"[^\W\d_]", nm): st["no usable name"] += 1; continue
    w = ad.split(); reg = PROV.get(w[0][:2], w[0]) if w else None; b = company_bid("KR-BRN", i)
    W.put("entities", b, no({"bid": b, "kind": "company", "one_person": True if one else None, "name": nm, "ids": [f"KR-BRN:{i}"], "country": "KR", "legal_form": "One-person business" if one else "Organisation without corporate form" if org else "Branch of a company" if mid == 85 else "Non-profit corporation" if mid == 82 else "Public body" if mid == 83 else "Branch of a foreign company" if mid == 84 else "Company", "status": "Insuring staff", "status_as_of": as_of,
        "region": reg, "city": w[1] if len(w) > 1 else None, "postcode": pc.zfill(5) if corp and pc.isdigit() else None, "address": ad if corp else None, "activity": act or None, "employees": staff or None, "employees_as_of": as_of if staff else None, "workplaces": places if places > 1 else None, "building_sites": sites or None, "insured_since": since, "ev": ev}))
    W.put("ids", b, {"id": f"KR-BRN:{i}", "bid": b, "method": "official_id"}); st["businesses"] += 1; st["companies" if corp else "organisations" if org else "one-person businesses"] += 1; st["50 staff or more"] += staff >= 50; by[reg] += 1
print("as of", as_of, by.most_common(6), flush=True)
if not TEST and st["businesses"] < 1_800_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({**dict(st), "as_of": as_of})
