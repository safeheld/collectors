"""Japan: National Tax Agency corporate number register, full data (every company, government body and other
organisation given a 13-digit corporate number: name, address, kind, status, change and closure dates).
The download page issues a one-time form token; the whole-country Unicode CSV is then requested with it.
Raw zip to src/reg/<day>/jp/ in 90MB parts. Prints sizes only."""
import os, re, sys, time, subprocess, html
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
day = time.strftime("%Y-%m-%d"); J = "/tmp/jp.cookies"; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
page = subprocess.run(["curl", "-sSL", "-A", UA, "-c", J, "-b", J, "https://www.houjin-bangou.nta.go.jp/download/zenken/"], capture_output=True).stdout.decode("utf-8", "ignore")
tok = re.search(r'name="(jp\.go\.nta\.houjin_bangou\.framework\.web\.common\.CNSFWTokenProcessor\.request\.token)"\s+value="([^"]+)"', page)
# file ids: the Unicode CSV section lists one whole-country file ("全国") followed by per-prefecture files
ids = re.findall(r'doDownload\((\d+)\)', page)
print("jp token", bool(tok), "file ids", len(ids), ids[:6], flush=True)
uni = page.find("csv-unicode"); cand = [i for i in re.findall(r'doDownload\((\d+)\)', page[uni:])] if uni >= 0 else ids
fid = cand[0] if cand else None
print("jp whole-country unicode file id", fid, flush=True)
f = "/tmp/jp.zip"
r = subprocess.run(["curl", "-sSL", "-A", UA, "-c", J, "-b", J, "-o", f, "-X", "POST", "https://www.houjin-bangou.nta.go.jp/download/zenken/index.html",
                    "--data-urlencode", f"{tok.group(1)}={tok.group(2)}", "--data-urlencode", "event=download", "--data-urlencode", f"selDlFileNo={fid}"])
data = open(f, "rb").read(); print("jp bytes", len(data), "zip" if data[:2] == b"PK" else data[:200], flush=True)
if data[:2] == b"PK":
    parts = [data[i:i + 90_000_000] for i in range(0, len(data), 90_000_000)]
    for i, p in enumerate(parts): store.put(f"src/reg/{day}/jp/all.zip.part{i:02d}", p)
    print("jp saved parts", len(parts), flush=True)
