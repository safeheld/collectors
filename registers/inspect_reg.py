import subprocess, functools, zipfile, io, re, os
print = functools.partial(print, flush=True)
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
def g(u, f="/tmp/o", t=280):
    r = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", str(t), "-A", UA, "-o", f, "-w", "%{http_code} %{size_download}", u], capture_output=True); return r.stdout.decode(), r.stderr.decode()[:120]
for n, u in (("INS", "https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets"), ("F13", "https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets")):
    print(n, g(u)); L = re.findall(r'href="([^"]+\.zip)"', open("/tmp/o", errors="ignore").read()); print(n, len(L), L[:3])
    if L:
        print(n, g("https://www.sec.gov" + L[0] if L[0].startswith("/") else L[0], "/tmp/z.zip")); a = zipfile.ZipFile("/tmp/z.zip")
        for i in a.infolist():
            print(n, i.filename, i.file_size)
            if i.filename.lower().endswith((".tsv", ".txt")): print(n, " head", a.open(i).readline().decode("utf-8", "replace").strip()[:500])
