"""China's Ministry of Commerce, public list of recorded investments abroad (境外投资企业（机构）备案结果公开名录): the company abroad, the Chinese company that founded it, the country. About 78,000 lines, ten a page.
Only the plain pages are opened, one at a time, a second apart, never the search box (it asks for a code typed by a person). If the site asks for a code or refuses, the reading stops for good. Saved every 200 pages, so a run goes on where the last one stopped.
Usage: cn_outbound.py [test]. Prints counts only."""
import gzip, html, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
H = "http://femhzs.mofcom.gov.cn"; START = H + "/fecpmvc_zj/pages/fem/CorpJWList.html"; WHO = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"; T0 = time.time(); TEST = "test" in sys.argv
def get(u):
    for t in range(4):
        r = subprocess.run(["curl", "-sSL", "-m", "60", "-b", "/tmp/mofcom.jar", "-c", "/tmp/mofcom.jar", "-A", WHO, "-w", "\n%{http_code}", u], capture_output=True); b = r.stdout.decode("utf8", "replace"); b, _, code = b.rpartition("\n")
        if code in ("401", "403", "429"): raise SystemExit(f"the ministry refuses ({code}): stopped for good")
        if code == "200" and "境内投资者名称" in b: return b
        time.sleep(15 * (t + 1))
    raise SystemExit(f"no answer from the ministry ({code}): goes on another day")
def lines(b):
    out = []
    for x in re.findall(r"<tr[^>]*>(.*?)</tr>", b, re.S):
        c = [" ".join(html.unescape(re.sub("<[^>]+>", " ", y)).split()) for y in re.findall(r"<td[^>]*>(.*?)</td>", x, re.S)]
        if len(c) == 3 and all(c): out.append(c)
    return out
b = get(START); link = next(x for x in re.findall(r'href="([^"]*pageNoLink[^"]*)"', b) if "sp=2&" in html.unescape(x)); link = H + html.unescape(link); total = int(re.search(r"共\s*(?:<[^>]*>)?\s*(\d+)", b)[1]); pages = (total + 9) // 10
print("lines on the list", total, "pages", pages, flush=True)
have = {int(k.split("/")[-1].split(".")[0]) for k, _ in store.ls("src/cn-outbound/")} if not TEST else set(); n = 0
for part in range(0, (pages + 199) // 200):
    if part in have: continue
    L = []
    for p in range(part * 200 + 1, min(pages, part * 200 + 200) + 1):
        if time.time() - T0 > 5.3 * 3600: print("time is up at part", part, flush=True); raise SystemExit(0)
        time.sleep(1); L += lines(get(link.replace("sp=2&", f"sp={p}&", 1)))
        if TEST and p >= 5: print("test", len(L), flush=True); raise SystemExit(0 if len(L) == 50 else 1)
    if len(L) < 1500 and part < pages // 200: raise SystemExit(f"part {part} is short ({len(L)}): not saved")
    store.put(f"src/cn-outbound/{part:03d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in L).encode())); n += len(L); print("part", part, len(L), round(time.time() - T0), "s", flush=True)
print("done, new lines", n, flush=True)
