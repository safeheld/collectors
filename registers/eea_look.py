"""Looks, without keeping anything, at the European Environment Agency's industrial reporting files (CC BY 4.0) and the US tax authority's list of foreign financial institutions: names of files, sizes, column names and counts only, never a line of a file."""
import collections, csv, io, re, subprocess, urllib.parse
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def get(u, m="300", *o): r = subprocess.run(["curl", "-sSL", "-m", m, "-A", UA, *o, "-w", "\n%{http_code} %{size_download} %{url_effective}", u], capture_output=True); b, _, c = r.stdout.rpartition(b"\n"); return b, c.decode() or r.stderr.decode()[-150:]
B = "https://sdi.eea.europa.eu/webdav/datastore/public/"
for v in ("eea_t_ied-eprtr_p_2007-2024_v16_r00/", "eea_t_ied-eprtr_p_2007-2024_v15_r00/", "eea_t_ied-eprtr_p_2007-2023_v14_r00/"):
    b, c = get(B + v); t = b.decode("utf-8", "replace"); L = sorted(set(re.findall(r'href="([^"]+)"', t))); print("==", v, c[:120], [urllib.parse.unquote(x).split("/")[-1] or x for x in L][:40])
    if c.startswith("200") and len(L) > 2:
        for x in L:
            if re.search(r"(?i)\.(csv|zip|7z|xlsx)$", x): h, c2 = get(urllib.parse.urljoin(B + v, x), "60", "-I"); print("   ", urllib.parse.unquote(x).split("/")[-1], re.findall(rb"(?i)content-length: (\d+)", h))
        break
for u in ("https://apps.irs.gov/app/fatcaFfiList/data/FFIListFull.csv",):
    b, c = get(u); print("==", u, c[:120]); R = list(csv.reader(io.StringIO(b.decode("utf-8", "replace"))))
    if len(R) > 1000: C = collections.Counter(r[2] for r in R[1:] if len(r) > 2); K = collections.Counter(r[0].split(".")[2] for r in R[1:] if r and r[0].count(".") == 3); print("columns", R[0], "rows", len(R) - 1, "countries", len(C), C.most_common(25), K)
