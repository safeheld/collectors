"""Earlier open-data copies of the UK company register: they name companies that have since been dissolved. Prints file names and sizes only."""
import json, subprocess, re
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
def get(u, *a, t=90): return subprocess.run(["curl", "-sSL", "--compressed", "--max-time", str(t), "-A", UA, *a, u], capture_output=True)
for u in ("http://web.archive.org/cdx/search/cdx?url=download.companieshouse.gov.uk/BasicCompanyData*&output=json&filter=statuscode:200&fl=timestamp,original,mimetype,length&limit=2000",
          "http://web.archive.org/cdx/search/cdx?url=download.companieshouse.gov.uk/en_output.html&output=json&fl=timestamp,statuscode&collapse=timestamp:4&limit=50"):
    r = get(u); print("P", u[:110], len(r.stdout), r.stderr[:200])
    try:
        for x in json.loads(r.stdout)[1:]: print("P  ", x)
    except Exception as e: print("P not json", type(e).__name__, r.stdout[:200])
r = get("https://archive.org/advancedsearch.php?q=companies+house+basic+company+data&fl[]=identifier&fl[]=title&fl[]=item_size&rows=50&output=json")
try: print("P ia", json.loads(r.stdout)["response"]["docs"])
except Exception as e: print("P ia", type(e).__name__, r.stdout[:200])
