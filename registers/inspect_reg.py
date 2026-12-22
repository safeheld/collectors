import subprocess, functools, zipfile, io, re, csv, collections
print = functools.partial(print, flush=True)
subprocess.run("pip install -q openpyxl pyxlsb", shell=True); import site, sys; sys.path.append(site.getusersitepackages()); import openpyxl
def g(u, f, t=280):
    r = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", str(t), "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", f, "-w", "%{http_code} %{size_download}", u], capture_output=True); return r.stdout.decode(), r.stderr.decode()[:120]
B = "https://climate.ec.europa.eu/document/download/"
for n, u in (("OPS", B + "ab2c1214-decb-40bc-bb0d-d37f080bdebd_en?filename=policy_ets_registry_operators_ets_en.xlsx"), ("VER", B + "53018483-62b3-499e-9ab9-b4a831cc44f4_en?filename=verified_emissions_2025_en.xlsx"), ("CMP", B + "f7de3320-ca3d-43d1-afd4-bf0b5d3d355f_en?filename=compliance_2025_code_en.xlsx")):
    print(n, g(u, "/tmp/x.xlsx"))
    try:
        w = openpyxl.load_workbook("/tmp/x.xlsx", read_only=True)
        for s in w.worksheets:
            k = 0
            for r in s.iter_rows(values_only=True):
                v = [str(x)[:40] for x in r if x is not None]
                if len(v) > 4: print(n, s.title, v[:40]); k += 1
                if k > 2: break
            print(n, s.title, "rows", s.max_row)
    except Exception as e: print(n, repr(e)[:200])
print("PAR", g("https://www.epa.gov/system/files/other-files/2024-10/ghgp_data_parent_company.xlsb", "/tmp/p.xlsb"))
from pyxlsb import open_workbook
with open_workbook("/tmp/p.xlsb") as w:
    print("PAR", w.sheets)
    with w.get_sheet(w.sheets[0]) as s:
        for i, r in enumerate(s.rows()):
            if i < 3: print("PAR", [str(c.v)[:40] for c in r][:20])
            else: break
print("SUM", g("https://www.epa.gov/system/files/other-files/2024-10/2023_data_summary_spreadsheets.zip", "/tmp/s.zip")); a = zipfile.ZipFile("/tmp/s.zip"); print("SUM", [(i.filename, i.file_size) for i in a.infolist()][-6:])
print("ECHO", g("https://echo.epa.gov/files/echodownloads/case_downloads.zip", "/tmp/z.zip")); a = zipfile.ZipFile("/tmp/z.zip")
R = lambda f: csv.DictReader(io.TextIOWrapper(a.open(f), encoding="utf-8", errors="replace"))
c = collections.Counter(); y = collections.Counter(); p = 0
for r in R("CASE_ENFORCEMENT_CONCLUSIONS.csv"): c[r["ENF_CONCLUSION_ACTION_CODE"]] += 1; y[r["SETTLEMENT_FY"]] += 1; p += float(r["FED_PENALTY_ASSESSED_AMT"] or 0) > 0
print("ECHO conclusions", c.most_common(8), sorted(y.items())[-12:], "with penalty", p); d = [r["DEFENDANT_NAME"] for r in R("CASE_DEFENDANTS.csv")]; print("ECHO defendants", len(d), len(set(d)))
print("ECHO types", collections.Counter(r["ACTIVITY_TYPE_DESC"] for r in R("CASE_ENFORCEMENTS.csv")).most_common(8), collections.Counter(r["PRIMARY_LAW"] for r in R("CASE_ENFORCEMENT_CONCLUSIONS.csv")).most_common(12))
