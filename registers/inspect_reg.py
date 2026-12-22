import subprocess, functools
print = functools.partial(print, flush=True)
for u in ("https://offshoreleaks-data.icij.org/offshoreleaks/csv/full-oldb.LATEST.zip", "https://daten.offeneregister.de/de_companies_ocdata.jsonl.bz2", "https://s3.eu-central-1.wasabisys.com/offeneregister/de_companies_ocdata.jsonl.bz2",
          "https://data.gov.ua/dataset/1c7f3815-3259-45e0-bdf1-64dca07ddc10", "https://dataset.gov.md/ro/dataset/11736-date-din-registrul-de-stat-al-unitatilor-de-drept-privind-intreprinderile-inregistrate-in-repu", "https://www.commerce.alaska.gov/cbp/DBDownloads/CorporationsDownload.CSV",
          "https://data.opensanctions.org/datasets/latest/peps/index.json", "https://query.wikidata.org/sparql?query=ASK%7B%7D&format=json", "https://huggingface.co/datasets/irlspbru/RFSD/resolve/main/README.md"):
    r = subprocess.run(["curl", "-sSIL", "--max-time", "60", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", u], capture_output=True).stdout.decode("utf8", "replace").split("\r\n")
    print("U", u[:80], [x for x in r if x.startswith("HTTP") or x.lower().startswith(("content-length", "content-type", "last-modified"))])
