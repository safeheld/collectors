import subprocess, re
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def head(u): return [x.strip()[:90] for x in subprocess.run(["curl", "-sSLI", "--max-time", "60", "-A", UA, u], capture_output=True).stdout.decode("utf8", "replace").split("\n") if re.match(r"(HTTP|content-length|last-mod)", x, re.I)][-3:]
B = "https://download.companieshouse.gov.uk/"
for m in ("November2026", "October2026", "September2026", "January2026", "December2025", "June2025", "December2024"):
    for d in ("", "archive/"): print("P", d, m, head(f"{B}{d}Accounts_Monthly_Data-{m}.zip"))
for d in ("2026-12-10", "2026-12-01", "2026-11-14", "2026-10-15"): print("P day", d, head(f"{B}Accounts_Bulk_Data-{d}.zip"))
t = subprocess.run(["curl", "-sSL", "--max-time", "60", "-A", UA, B + "en_monthlyaccountsdata.html"], capture_output=True).stdout.decode("utf8", "replace"); i = t.find("Previous month"); print("P html", re.sub(r"\s+", " ", t[-1500:]))
