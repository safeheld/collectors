"""What is publicly known about the software a website runs and the breaches a company has had. Three public records in one small file, read by the supplier checks:
 - when each version of thirteen common web programs stops getting security repairs (endoflife.date, MIT licence)
 - the known weaknesses of those programs with the versions they are in (US National Vulnerability Database, a work of the US government), marked where the US cyber agency CISA has seen them used in attacks
 - breaches made public, by the web address of the company they happened to (Have I Been Pwned, CC BY 4.0). No person's address or password is in that list, only the company, the day, how many accounts and what kinds of data
Prints counts only.   Output: src/cyber/ref.json.gz      Usage: cyber.py [first year]      test: OUT=<file> cyber.py 2024"""
import collections, gzip, io, json, os, sys, time, urllib.request, zipfile
OUT = os.environ.get("OUT"); H = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com"}; FROM = int(sys.argv[1]) if len(sys.argv) > 1 else 2002; st = collections.Counter()
if not OUT: sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
def get(u):
    for t in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=180).read()
        except Exception as e: err = e; time.sleep(5 * (t + 1))
    raise SystemExit(f"{u}: {err}")
EOL = {"php": "php", "apache-http-server": "apache", "nginx": "nginx", "openssl": "openssl", "wordpress": "wordpress", "drupal": "drupal", "joomla": "joomla", "tomcat": "tomcat", "jquery": "jquery", "magento": "magento", "typo3": "typo3", "moodle": "moodle"}
CPE = {"php:php": "php", "apache:http_server": "apache", "nginx:nginx": "nginx", "f5:nginx": "nginx", "f5:nginx_open_source": "nginx", "openssl:openssl": "openssl", "wordpress:wordpress": "wordpress", "drupal:drupal": "drupal", "joomla:joomla\\!": "joomla", "joomla:joomla_cms": "joomla", "apache:tomcat": "tomcat", "jquery:jquery": "jquery", "magento:magento": "magento", "adobe:magento_open_source": "magento", "typo3:typo3": "typo3", "moodle:moodle": "moodle", "microsoft:internet_information_services": "iis", "microsoft:internet_information_server": "iis"}
eol = {}
for k, p in EOL.items(): eol[p] = [[str(c["cycle"]), c["eol"] if isinstance(c.get("eol"), str) else bool(c.get("eol")), c.get("latest")] for c in json.loads(get(f"https://endoflife.date/api/{k}.json"))]; st["versions with an end date"] += len(eol[p])
eol["iis"] = [["10.0", False, None], ["8.5", "2023-10-10", None], ["8.0", "2023-10-10", None], ["7.5", "2020-01-14", None], ["7.0", "2020-01-14", None], ["6.0", "2015-07-14", None]]   # IIS follows the Windows Server it comes with (Microsoft lifecycle pages)
kev = {v["cveID"]: v["dateAdded"] for v in json.loads(get("https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"))["vulnerabilities"]}; st["weaknesses CISA has seen used"] = len(kev)
cve = collections.defaultdict(list)
for y in range(FROM, time.gmtime().tm_year + 1):
    z = zipfile.ZipFile(io.BytesIO(get(f"https://nvd.nist.gov/feeds/json/cve/2.0/nvdcve-2.0-{y}.json.zip")))
    for v in json.load(z.open(z.namelist()[0]))["vulnerabilities"]:
        c = v["cve"]; st["weaknesses read"] += 1
        if c.get("vulnStatus") == "Rejected": continue
        R = collections.defaultdict(list)
        for g in c.get("configurations") or []:
            if g.get("operator") == "AND" and len(g["nodes"]) > 1: continue   # only together with something else: the site does not show that
            for n in g["nodes"]:
                if n.get("operator") == "AND": continue
                for m in n["cpeMatch"]:
                    q = m["criteria"].split(":"); p = CPE.get(":".join(q[3:5]))
                    if not p or not m.get("vulnerable") or q[2] != "a" or q[10] not in ("*", "-"): continue   # q[10]: for one platform only, such as a plug-in for something else
                    e = None if q[5] in ("*", "-") else q[5] + ("" if q[6] in ("*", "-") else q[6]); r = [m.get("versionStartIncluding"), m.get("versionStartExcluding"), m.get("versionEndIncluding"), m.get("versionEndExcluding"), e]
                    if any(r): R[p].append(r)
        if not R: continue
        M = c.get("metrics") or {}; s = max([x["cvssData"]["baseScore"] for k in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30") for x in M.get(k) or []] or [x["cvssData"]["baseScore"] for x in M.get("cvssMetricV2") or []] or [0])
        if s < 7 and c["id"] not in kev: continue
        for p, r in R.items(): cve[p].append([c["id"], s, 1 if c["id"] in kev else 0, r]); st["serious weaknesses kept"] += 1
    print(y, dict(st), flush=True)
br = collections.defaultdict(list)
for b in json.loads(get("https://haveibeenpwned.com/api/v3/breaches")):
    if not b["Domain"] or b["IsFabricated"] or b["IsSensitive"] or b["IsSpamList"] or b["IsRetired"] or b["IsMalware"] or b.get("IsStealerLog"): st["breaches left out"] += 1; continue
    br[b["Domain"].lower().removeprefix("www.")].append([b["Title"], b["BreachDate"], b["PwnCount"], b["DataClasses"][:12], 1 if b["IsVerified"] else 0, b["Name"]]); st["breaches"] += 1
if st["breaches"] < 500 or st["weaknesses CISA has seen used"] < 1000 or FROM == 2002 and st["serious weaknesses kept"] < 1000: raise SystemExit("too little read: nothing written")
b = gzip.compress(json.dumps({"built": time.strftime("%Y-%m-%d", time.gmtime()), "eol": eol, "cve": cve, "breaches": br}, separators=(",", ":")).encode(), 9); print({k: len(v) for k, v in cve.items()}, "bytes", len(b))
open(OUT, "wb").write(b) if OUT else store.put("src/cyber/ref.json.gz", b)
