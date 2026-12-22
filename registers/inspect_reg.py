import subprocess, functools, re, zipfile, io
print = functools.partial(print, flush=True)
def g(u, n=1500, t=100, f="/tmp/o"):
    x = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", str(t), "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", f, "-w", "%{http_code} %{size_download}", u], capture_output=True); return x.stdout.decode(), open(f, errors="replace").read()[:n]
print("SI", g("https://podatki.gov.si/dataset/9ee1a9aa-c224-4995-b2ad-3760d7af0748/resource/3ac0b7fc-eaf3-4bd6-81c0-5ade530dc9a6/download/tmpposlovniregisterslovenijeu5tv5n.zip", 0, 200, "/tmp/z.zip")[0])
z = zipfile.ZipFile("/tmp/z.zip")
for i in z.infolist()[:8]:
    b = z.open(i).read(3000); print("SI", i.filename, i.file_size, b.decode("utf-8", "replace")[:1500].replace("\n", " | "))
seen = set(); todo = ["https://www.data.gov.cy/en/high-value-datasets-hvds", "https://www.data.gov.cy/en/search?s=companies&f%5B0%5D=content_type%3Adataset.dataset", "https://www.data.gov.cy/en/search?s=registrar&f%5B0%5D=content_type%3Adataset.dataset"]
for u in todo:
    c, b = g(u, 900000); L = [(re.sub(r"<[^>]+>|\s+", " ", t).strip()[:70], h) for h, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b)]; print("CY", u, c, [x for x in L if re.search(r"compan|registr|legal|dataset", x[0] + x[1], re.I)][:25])
