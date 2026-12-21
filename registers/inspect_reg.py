import urllib.request, re, io
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=90).read()
b = get("https://eservices.mas.gov.sg/fid/institution?sector=Payments&category=Major%20Payment%20Institution")
t = b.decode(errors="replace")
print("hrefs", len(re.findall(r'href="/fid/institution/detail/', t)))
for m in re.findall(r'href="(/fid/institution/detail/[^"]+)"', t)[:3]: print("  d", m[:120])
for m in set(re.findall(r'href="([^"]*(?:page|Page)[^"]*)"', t)): print("  p", m[:160])
base="https://eservices.mas.gov.sg/fid/institution?sector=Payments&category=Major%20Payment%20Institution"
for q in ["&page=2","&pageNumber=2","&count=500","&pageSize=500","&rows=500","&p=2"]:
    try:
        tt=get(base+q).decode(errors="replace"); d=re.findall(r'href="(/fid/institution/detail/[^"]+)"', tt); print("Q", q, len(d), d[:1])
    except Exception as e: print("Q", q, "ERR", repr(e)[:80])
print("pager", set(re.findall(r'(?:data-page|onclick)="[^"]{0,120}"', t)))
print("count text", re.findall(r'(\d[\d,]*)\s+(?:results|records|institutions|Results)', t)[:5])
i = t.find("/fid/institution/detail/"); print(re.sub(r"\s+", " ", t[i-600:i+400]))
import subprocess; subprocess.run(["pip","install","-q","--break-system-packages","openpyxl"])
import sys, site; sys.path += site.getsitepackages() + [site.getusersitepackages()]
import openpyxl
for f in ["en_kasoutuka", "denshikessaisyudan", "dpc", "fiisp"]:
    wb = openpyxl.load_workbook(io.BytesIO(get(f"https://www.fsa.go.jp/en/regulated/licensed/{f}.xlsx")), read_only=True)
    for ws in wb.worksheets[:2]:
        rows = list(ws.iter_rows(values_only=True))
        print("XL", f, ws.title, len(rows))
        for r in rows[:6]: print("   ", [str(x)[:40] for x in r if x is not None][:8])
