import subprocess, functools, json, re
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def sh(u, *a): return subprocess.run(["curl", "-sSL", "--max-time", "90", "-A", UA, *a, u], capture_output=True).stdout.decode("utf8", "replace")
print("U FMCSA", sh("https://data.transportation.gov/resource/az4n-8mr2.json?$limit=2")[:3500])
print("U FMCSA n", sh("https://data.transportation.gov/resource/az4n-8mr2.json?$select=business_org_desc,status_code,count(*)&$group=business_org_desc,status_code&$order=count(*)%20desc&$limit=30")[:2500])
for u in ("https://www.irs.gov/pub/irs-soi/eo1.csv", "https://www.irs.gov/pub/irs-soi/eo2.csv", "https://www.irs.gov/pub/irs-soi/eo3.csv", "https://www.irs.gov/pub/irs-soi/eo4.csv", "https://askebsa.dol.gov/FOIA%20Files/2024/Latest/F_5500_2024_Latest.zip", "https://askebsa.dol.gov/FOIA%20Files/2025/Latest/F_5500_2025_Latest.zip", "https://askebsa.dol.gov/FOIA%20Files/2024/Latest/F_5500_SF_2024_Latest.zip", "https://download.cms.gov/nppes/NPI_Files.html"):
    print("U", u[-50:], [x for x in sh(u, "-I").split("\r\n") if re.match(r"(?i)HTTP|content-(type|length)|last-mod", x)])
print("U eo1", sh("https://www.irs.gov/pub/irs-soi/eo1.csv", "-r", "0-900"))
print("U npi", re.findall(r'href="([^"]+\.zip)"', sh("https://download.cms.gov/nppes/NPI_Files.html"))[:6])
print("U adv", re.findall(r'href="([^"]*(?:adv|ia)[^"]*\.zip)"', sh("https://www.sec.gov/data-research/sec-markets-data/information-about-registered-investment-advisers-exempt-reporting-advisers", "-A", "Buckingham Capital Consulting info@buckinghamcapitalconsulting.com"))[:8])
