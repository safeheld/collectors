"""South Korea: every seller that has declared an online or mail-order business (Fair Trade Commission, open data, no restriction on use, renewed weekly).
Only sellers registered as a corporation are kept: name, business number, representative, address, web shop, whether trading or closed. Sole traders, telephone numbers and
e-mail addresses are dropped as each file is read. One file a district; what has been read is kept on disk, so a run that is cut off goes on where it stopped.
Prints counts only. Usage: kr_sellers.py [folder]"""
import csv, gzip, io, json, os, subprocess, sys, time, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
D = sys.argv[1] if len(sys.argv) > 1 else "/tmp/kr"; os.makedirs(D, exist_ok=True); csv.field_size_limit(10**8)
B = "https://www.ftc.go.kr/www/"; PAGE = B + "selectBizCommOpenList.do?key=255"; UA = "Buckingham-Intelligence/1.0 (hello@safeheld.com)"; st = collections.Counter()
P = {"6110000": "서울특별시", "6130000": "전남광주통합특별시", "6260000": "부산광역시", "6270000": "대구광역시", "6280000": "인천광역시", "6290000": "광주광역시", "6300000": "대전광역시", "6310000": "울산광역시", "6410000": "경기도", "6430000": "충청북도", "6440000": "충청남도",
     "6460000": "전라남도", "6470000": "경상북도", "6480000": "경상남도", "6500000": "제주특별자치도", "6530000": "강원특별자치도", "6540000": "전북특별자치도", "5690000": "세종특별자치시"}
def curl(*a, t=240):
    for i in range(5):
        r = subprocess.run(["curl", "-sSfL", "-m", str(t), "-A", UA, "-e", PAGE, *a], capture_output=True)
        if r.returncode == 0: return r.stdout
        time.sleep(4 * (i + 1))
    return None
def one(name, out):
    b = curl("-G", B + "downloadBizComm.do", "--data-urlencode", "atchFileUrl=dataopen", "--data-urlencode", "atchFileNm=" + name)
    if not b or "사업자등록번호".encode() not in b[:2000] and "사업자등록번호".encode("cp949") not in b[:2000]: st["not_read"] += 1; return False
    t = b.decode("utf-8-sig", "replace") if "사업자등록번호".encode() in b[:2000] else b.decode("cp949", "replace"); n = 0; rows = []
    for r in csv.DictReader(io.StringIO(t, newline="")):
        n += 1
        if (r.get("법인여부") or "").strip() != "법인": continue
        q = "".join(c for c in r.get("사업자등록번호") or "" if c.isdigit())
        if len(q) != 10 or not (r.get("상호") or "").strip(): st["left_out"] += 1; continue
        g = lambda k: (lambda v: "" if v in ("null", "N/A", "-") else v)(" ".join((r.get(k) or "").split()))
        rows.append({k: v for k, v in {"i": q, "n": g("상호"), "p": g("대표자명"), "a": g("사업장소재지(도로명)") or g("사업장소재지"), "s": g("업소상태"), "d": g("신고일자"), "w": g("인터넷도메인"), "g": g("취급품목"), "h": g("판매방식")}.items() if v})
    st["sellers"] += n; st["corporations"] += len(rows); tmp = out + ".part"
    with gzip.open(tmp, "wt", encoding="utf-8") as f: f.write("\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n")
    os.rename(tmp, out); return True
bad = []
for c, p in P.items():
    J = json.loads(curl("-X", "POST", "-d", f"bestAreaInstCd=2&upAreaInstCd={c}", B + "ajaxInstOrgnztList.do", t=60) or b"[]")
    for name, a in [(f"통신판매사업자_{p}.csv" if x["areaNm"] == p else f"통신판매사업자_{p}_{x['areaNm']}.csv", x["areaInstCd"]) for x in J] or [(f"통신판매사업자_ALL_{p} 전체.csv", c)]:
        out = os.path.join(D, f"{a}.jl.gz")
        if os.path.exists(out) or one(name, out): continue
        bad.append(name)
    print("kr", c, len(J), dict(st), "not read", len(bad), flush=True)
L = {}
for f in sorted(os.listdir(D)):
    if f.endswith(".jl.gz"):
        for line in gzip.open(os.path.join(D, f), "rt", encoding="utf-8"):
            if line.strip():
                r = json.loads(line); h = L.setdefault(r["i"], r)
                if h is not r:   # one company may have declared several shops: the newest live entry speaks, every web shop is kept
                    w = list(dict.fromkeys([x for x in (h.get("ws") or [h.get("w")]) + [r.get("w")] if x])); best = max(h, r, key=lambda x: (x.get("s") == "정상영업", x.get("d", ""))); L[r["i"]] = {**best, "ws": w[:12]}
if len(bad) > 12: raise SystemExit(f"REFUSED: {len(bad)} districts not read")
store.put("src/reg/kr-sellers.jl.gz", gzip.compress(("\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in L.values()) + "\n").encode()))
print("kr companies", len(L), "trading", sum(x.get("s") == "정상영업" for x in L.values()), "with a web shop", sum(bool(x.get("w") or x.get("ws")) for x in L.values()), "not read", bad, flush=True)
