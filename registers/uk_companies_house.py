"""UK Companies House free bulk company file (all live companies), monthly."""
import csv, io, re, sys, os, time, zipfile, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from chunks import Chunker
UA = {"User-Agent": "Buckingham-Intelligence/1.0"}
base = "https://download.companieshouse.gov.uk/"
page = urllib.request.urlopen(urllib.request.Request(base + "en_output.html", headers=UA), timeout=60).read().decode()
f = re.findall(r'(BasicCompanyDataAsOneFile-\d{4}-\d{2}-\d{2}\.zip)', page)[0]
print("file", f, flush=True)
urllib.request.urlretrieve(base + f, "/tmp/ch.zip")
z = zipfile.ZipFile("/tmp/ch.zip"); name = z.namelist()[0]
stamp = f.split("-", 1)[1][:10]
c = Chunker(f"src/uk-ch/{stamp}")
with z.open(name) as fh:
    r = csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"))
    for row in r:
        row = {k.strip(): (v or "").strip() for k, v in row.items() if k}
        sic = [row.get(f"SICCode.SicText_{i}", "") for i in range(1, 5)]
        prev = [row.get(f"PreviousName_{i}.CompanyName", "") for i in range(1, 6)]
        c.add({"num": row.get("CompanyNumber"), "name": row.get("CompanyName"), "cat": row.get("CompanyCategory"),
               "status": row.get("CompanyStatus"), "origin": row.get("CountryOfOrigin"), "inc": row.get("IncorporationDate"),
               "diss": row.get("DissolutionDate"), "pc": row.get("RegAddress.PostCode"), "a1": row.get("RegAddress.AddressLine1"),
               "town": row.get("RegAddress.PostTown"), "sic": [s for s in sic if s], "prev": [p for p in prev if p]})
c.close({"source": base + f, "fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
