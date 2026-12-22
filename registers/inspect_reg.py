import subprocess, functools, zipfile, io, re, os
print = functools.partial(print, flush=True)
def g(u, f=None, t=200):
    r = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", str(t), "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", f or "/tmp/o", "-w", "%{http_code} %{size_download} %{content_type}", u], capture_output=True); return r.stdout.decode(), r.stderr.decode()[:120]
def z(name, u, t=280):
    m = g(u, "/tmp/z.zip", t); print(name, m)
    try:
        a = zipfile.ZipFile("/tmp/z.zip")
        for i in a.infolist()[:14]:
            print(name, i.filename, i.file_size)
            if i.filename.lower().endswith((".csv", ".txt")) and i.file_size: print(name, " head", a.open(i).readline().decode("utf-8", "replace").strip()[:900])
    except Exception as e: print(name, type(e).__name__, open("/tmp/z.zip", "rb").read(200) if os.path.exists("/tmp/z.zip") else "")
z("ECHOcase", "https://echo.epa.gov/files/echodownloads/case_downloads.zip")
z("ECHOexp", "https://echo.epa.gov/files/echodownloads/echo_exporter.zip")
print("OSHA", g("https://enforcedata.dol.gov/views/data_catalogs.php")); print("OSHA", re.findall(r'href="([^"]*(?:osha|whd)[^"]*)"', open("/tmp/o", errors="ignore").read())[:20])
print("WHD", g("https://enfxfr.dol.gov/data_catalog/WHD/whd_whisard_20261221.csv.zip"))
print("DOLapi", g("https://enfxfr.dol.gov/data_catalog/")); print("DOLapi", re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", open("/tmp/o", errors="ignore").read()))[:600])
print("GHGRP", g("https://www.epa.gov/ghgreporting/data-sets")); print("GHGRP", re.findall(r'href="([^"]*(?:parent|zip|xlsx)[^"]*)"', open("/tmp/o", errors="ignore").read())[:15])
print("ETS", g("https://climate.ec.europa.eu/eu-action/eu-emissions-trading-system-eu-ets/union-registry_en")); print("ETS", re.findall(r'href="([^"]*(?:xlsx|xls|zip|compliance|verified)[^"]*)"', open("/tmp/o", errors="ignore").read())[:25])
print("EUTL", g("https://www.euets.info/download")); print("EUTL", re.findall(r'href="([^"]*(?:zip|csv)[^"]*)"', open("/tmp/o", errors="ignore").read())[:10])
print("PRTR", g("https://industry.eea.europa.eu/download")); print("PRTR", re.findall(r'href="([^"]*(?:zip|csv|accdb|datashare)[^"]*)"', open("/tmp/o", errors="ignore").read())[:10])
print("HSE", g("https://resources.hse.gov.uk/convictions/")); print("EAuk", g("https://environment.data.gov.uk/public-register/enforcement-action/registration?_limit=2&_format=json")); print("EAuk", open("/tmp/o", errors="ignore").read()[:900])
