"""Japan: who signs for licensed construction and real-estate companies, from the licence search of the Ministry of Land, Infrastructure, Transport and Tourism (https://etsuran2.mlit.go.jp/TAKKEN/).
The ministry's site is under the Public Data License 1.0, business use allowed with the source named; the search has no robots file and no human check. About 618,000 licences.
Read by prefecture of head office, 50 lines a page, one page at a time. Kept: licence number, company, representative, prefecture and town. Sole traders (no company word in the name) are left out.
One file a prefecture, kind and month: src/reg/jp-licences/<con|re>-<prefecture>.<YYYYMM>.tsv.gz; one already read this month is not read again. Prints counts only.
Usage: jp_licences.py <con|re> <first prefecture> <last prefecture> [pages at most, prints counts, stores nothing]"""
import collections, gzip, html, os, re, subprocess, sys, tempfile, time, unicodedata, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
B = "https://etsuran2.mlit.go.jp/TAKKEN/"; PAGE = {"con": "kensetuKensaku.do", "re": "takkenKensaku.do"}; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; JAR = tempfile.mktemp(); st = collections.Counter(); T0 = time.time()
KIND, A, Z = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); MOST = int(sys.argv[4]) if len(sys.argv) > 4 else None
FORM = {"（株）": "株式会社", "（有）": "有限会社", "（資）": "合資会社", "（名）": "合名会社", "（同）": "合同会社", "（合）": "合同会社"}
CORP = re.compile(r"（[^）]{1,3}）|株式会社|有限会社|合同会社|合資会社|合名会社|協同組合|組合|法人|公社|連合会"); clean = lambda x: " ".join(str(x or "").split())
def ask(pref, page, cmd, total=0, pages=0):
    d = {"CMD": cmd, "caller": "KS" if KIND == "con" else "TK", "rdoSelect": "1", "comNameKanaOnly": "", "comNameKanjiOnly": "", "rdoSelectJoken": "1", "licenseNoKbn": "", "licenseNoFrom": "", "licenseNoTo": "", "choice": "1", "kenCode": f"{pref:02d}", "gyosyu": "", "gyosyuType": "", "keyWord": "", "sortValue": "2", "rdoSelectSort": "1", "dispCount": "50", "dispPage": page, "pageListNo1": page, "pageListNo2": page, "resultCount": total, "pageCount": pages}
    d.update({"sv_" + k: d[k] for k in ("rdoSelect", "rdoSelectJoken", "rdoSelectSort", "kenCode", "choice", "gyosyu", "gyosyuType", "keyWord", "sortValue", "comNameKanaOnly", "comNameKanjiOnly", "licenseNoKbn", "licenseNoFrom", "licenseNoTo", "dispCount", "dispPage", "pageListNo1", "pageListNo2")})
    for t in range(7):
        r = subprocess.run(["curl", "-sS", "--fail", "-m", "90", "-A", UA, "-b", JAR, "-c", JAR, B + PAGE[KIND], "--data", urllib.parse.urlencode(d)], capture_output=True); s = r.stdout.decode("cp932", "replace"); time.sleep(0.5)
        if "resultCount" in s: return s
        time.sleep(15 * (t + 1))
    return None
val = lambda s, k: int((re.search(rf'name="{k}"[^>]*value="(\d+)"', s) or [0, 0])[1])
cell = lambda x: clean(html.unescape(re.sub(r"<[^>]+>", " ", x)))
def lines(s):
    for r in re.findall(r"<tr.*?</tr>", s, flags=re.S):
        k = re.search(r"js_ShowDetail\('(\d+)'\)", r)
        if k: yield k.group(1), [cell(x) for x in re.findall(r"<td.*?</td>", r, flags=re.S)]
fresh = {} if MOST else {k: 1 for k, _ in store.ls("src/reg/jp-licences/")}
for pref in range(A, Z + 1):
    f = f"src/reg/jp-licences/{KIND}-{pref:02d}.{time.strftime('%Y%m')}.tsv.gz"
    if f in fresh: st["prefectures already read this month"] += 1; continue
    s = ask(pref, 1, "search")
    if not s: raise SystemExit("the search site does not answer")
    total, pages, page, done, out = val(s, "resultCount"), val(s, "pageCount"), 1, set(), []
    while True:
        got = 0
        for key, c in lines(s):
            got += 1
            if key in done: continue
            done.add(key); _, office, no_, nm, who = c[:5]; addr = c[-1]
            if not CORP.search(nm): st["sole traders left out"] += 1; continue
            for a, z in FORM.items(): nm = nm.replace(a, z)
            m = re.match(r"(北海道|東京都|(?:大阪|京都)府|.{2,3}県)(.+?郡.+?[町村]|.+?市.+?区|.+?[市区町村])?", addr); who = clean(unicodedata.normalize("NFKC", who))
            out.append("\t".join([key, clean(f"{office} {no_}"), nm, who, (m and m.group(1)) or "", (m and m.group(2)) or ""])); st["companies"] += 1; st["with a representative"] += len(who) > 1
        if not got or page >= min(pages, MOST or 10**6): break
        page += 1; s = ask(pref, page, "selectPage", total, pages)
        if not s: raise SystemExit(f"stopped answering at page {page} of prefecture {pref}: this prefecture is not stored")
    if not MOST:
        if len(done) < 0.97 * total: print("prefecture", pref, "incomplete:", len(done), "of", total, "not stored", flush=True); st["incomplete"] += 1; continue
        store.put(f, gzip.compress(("\n".join(out) + "\n").encode()))
    print(KIND, pref, "licences stated", total, "read", len(done), "companies", len(out), "seconds", int(time.time() - T0), flush=True)
print(dict(st), flush=True)
if st["incomplete"]: raise SystemExit(1)
