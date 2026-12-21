"""UK Sanctions List: print the header row and the name-related cells of the EVRAZ rows (public list)."""
import csv, io, urllib.request
t = list(csv.reader(io.StringIO(urllib.request.urlopen(urllib.request.Request("https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv", headers={"User-Agent": "Mozilla/5.0"}), timeout=300).read().decode("utf-8-sig", "ignore"))))
hi = next(i for i, r in enumerate(t[:10]) if any("unique id" in (c or "").lower() for c in r)); hdr = t[hi]
print("uk header", [(i, h) for i, h in enumerate(hdr)])
for r in t[hi + 1:]:
    if any("EVRAZ" in (c or "").upper() for c in r):
        print("uk row", [(hdr[i], c) for i, c in enumerate(r) if c and i < len(hdr) and ("name" in hdr[i].lower() or "type" in hdr[i].lower() or "regist" in hdr[i].lower() or "birth" in hdr[i].lower() or "national" in hdr[i].lower())][:20]); break
