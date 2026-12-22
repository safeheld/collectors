import subprocess, functools, re, zipfile, os
print = functools.partial(print, flush=True)
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def g(u, n=1500, t=100, f="/tmp/o"):
    x = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", str(t), "-A", UA, "-o", f, "-w", "%{http_code} %{size_download}", u], capture_output=True); return x.stdout.decode(), open(f, errors="replace").read()[:n]
B = "https://www.data.gov.cy"; c, b = g(B + "/en/search?s=companies&f%5B0%5D=content_type%3Adataset.dataset", 900000)
L = list(dict.fromkeys(h for h in re.findall(r'href="([^"]+)"', b) if re.search(r"/(dataset|node)/", h))); print("CY", L[:20])
for h in L[:4]:
    c, b = g(h if h.startswith("http") else B + h, 900000); R = [x for x in dict.fromkeys(re.findall(r'(?:href|data-url|src)="([^"]+)"', b)) if re.search(r"\.(csv|zip|xlsx|json|xml)|download|resource|distribution", x, re.I)]; print("CY", h, c, re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", b, re.S).group(1)) if "<title>" in b else "", R[:14])
    for r in R[:10]:
        if re.search(r"\.csv", r, re.I):
            u = r if r.startswith("http") else B + r; x = subprocess.run(["curl", "-sSL", "--max-time", "40", "-A", UA, "-r", "0-1500", u], capture_output=True).stdout; print("CY csv", u, x[:900].decode("utf-8", "replace").replace("\n", " | ").split(" | ")[0][:600])
u = "https://podatki.gov.si/dataset/9ee1a9aa-c224-4995-b2ad-3760d7af0748/resource/3ac0b7fc-eaf3-4bd6-81c0-5ade530dc9a6/download/tmpposlovniregisterslovenijeu5tv5n.zip"
for i in range(20):
    subprocess.run(["curl", "-sS", "-C", "-", "--connect-timeout", "20", "--speed-time", "40", "--speed-limit", "800", "--max-time", "900", "-A", UA, "-o", "/tmp/z.zip", u]); s = os.path.getsize("/tmp/z.zip") if os.path.exists("/tmp/z.zip") else 0
    if s >= 19000000: break
print("SI size", s)
z = zipfile.ZipFile("/tmp/z.zip")
for i in z.infolist()[:8]: print("SI", i.filename, i.file_size, z.open(i).read(2500).decode("utf-8", "replace").replace("\n", " ").replace("\r", ""))
