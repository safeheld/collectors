import subprocess, re
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
for p in ("en_monthlyaccountsdata.html", "en_accountsdata.html", "historicmonthlyaccountsdata.html"):
    t = subprocess.run(["curl", "-sSL", "--max-time", "60", "-A", UA, "https://download.companieshouse.gov.uk/" + p], capture_output=True).stdout.decode("utf8", "replace")
    print("P", p, len(t), re.findall(r'href="([^"]+)"', t)[:60]); print("P text", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[600:2200])
