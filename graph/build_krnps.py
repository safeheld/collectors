"""krnps-v1: every company in South Korea with three or more staff in the National Pension, with its head count, joiners and leavers that month. Source: National Pension Service, workplaces insured (https://www.data.go.kr/data/15083277/fileData.do), whole file renewed
every month, no account needed; licence on the page: no restriction on use ("이용허락범위 제한 없음"). Only corporations are kept: the workplaces of private persons are left out, and so are street addresses.
The file prints only the first six digits of the business number: each record keeps them as `brn_first6`, and a join to the FTC list (reg6-v1, full numbers) needs the name and those six digits together. It names no directors.
Prints counts only.   Usage: build_krnps.py [test] [file.csv]"""
import os, sys, collections, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import io
P = "15083277"; PAGE = f"https://www.data.go.kr/data/{P}/fileData.do"; st = collections.Counter(); by = collections.Counter(); F = next((a for a in ARGS if a.endswith(".csv")), None)
def get(u, to=None):   # the site drops connections now and then
    for t in range(8):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "900", "-A", UA, "-e", PAGE, *(["-o", to] if to else []), u], capture_output=True)
        if r.returncode == 0 and (to or r.stdout): return r.stdout
        time.sleep(6 * (t + 1))
    raise SystemExit("not reachable, nothing written: " + u[:100])
if not F:
    h = get(PAGE).decode("utf-8", "replace"); d = re.search(rf"fn_fileDataDown\('{P}',\s*'(uddi:[\w-]+)'", h).group(1)
    if "이용허락범위 제한 없음" not in h: raise SystemExit("the licence line has changed: nothing written")
    a = json.loads(get(f"https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?publicDataPk={P}&publicDataDetailPk={d}&fileDetailSn=1")); a = re.search(r'"atchFileId":\s*"(FILE_\d+)"', json.dumps(a)).group(1)
    F = "/tmp/krnps.csv"; get(f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={a}&fileDetailSn=1&insertDataPrcus=N", F)
W = writer("krnps-v1"); X = {}; num = lambda x: int(float(x)) if re.fullmatch(r"\d+(\.\d+)?", x or "") else 0; month = None
for r in csv.DictReader(io.TextIOWrapper(open(F, "rb"), "cp949", errors="replace")):
    r = {k.split(" ")[0]: v.strip() for k, v in r.items() if k}; st["workplaces"] += 1; month = r["자료생성년월"]
    if r["사업장형태구분코드"] != "1": st["workplaces of private persons, left out"] += 1; continue
    live = r["사업장가입상태코드"] == "1"; nm = clean(r["사업장명"]); n = r["사업자등록번호"][:6]
    if len(nm) < 2: continue
    o = X.setdefault((nm, n), {"m": 0, "in": 0, "out": 0, "w": 0, "live": False, "t": r["사업장업종코드명"], "d": "9999", "a": ""}); o["w"] += live; o["live"] |= live
    if live: o["m"] += num(r["가입자수"]); o["in"] += num(r["신규취득자수"]); o["out"] += num(r["상실가입자수"])
    o["d"] = min(o["d"], r["적용일자"] or "9999"); o["a"] = o["a"] or " ".join((r["사업장도로명상세주소"] or r["사업장지번상세주소"]).split()[:2])
for (nm, n), o in X.items():
    b = company_bid("KR-NPS", f"{n}|{re.sub(r'\s', '', nm)}"); form = "Corporation" if re.search(r"\(주\)|주식회사|㈜", nm) else "Limited company" if re.search(r"\(유\)|유한", nm) else None
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": "KR", "brn_first6": n, "legal_form": form, "region": o["a"] or None, "activity": o["t"] if o["t"] not in ("", "해당없음") else None, "status": "Insuring staff" if o["live"] else "Left the pension scheme", "status_as_of": month, "employees": o["m"] or None, "employees_as_of": month if o["m"] else None,
        "joined_that_month": o["in"] or None, "left_that_month": o["out"] or None, "workplaces": o["w"] if o["w"] > 1 else None, "insured_since": o["d"] if o["d"] != "9999" else None, "identity": "unresolved", "ev": {"src": "kr-nps-workplaces", "as_of": month, "seen": DAY, "url": PAGE}}))
    st["companies"] += 1; st["insuring staff today"] += o["live"]; st["50 staff or more"] += o["m"] >= 50; st["500 staff or more"] += o["m"] >= 500; by[(o["a"] or "?").split()[0] if o["a"] else "?"] += 1
print("month", month, by.most_common(6), flush=True)
if not TEST and st["companies"] < 400_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({**dict(st), "month": month})
