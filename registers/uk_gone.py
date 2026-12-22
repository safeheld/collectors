"""UK companies that have left the live register: read from earlier copies of Companies House's own open data file, held by the Internet Archive.
Newest copy first, so each company is kept as it was last published. Output: src/uk-gone/{stamp}/. Run once; graph/build_ukgone.py joins it."""
import csv, gzip, io, json, os, re, subprocess, sys, time, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from chunks import Chunker, store
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
F = "BasicCompanyDataAsOneFile-"
COPIES = [("20260708040113", "2026-07-01"), ("20260110024746", "2026-01-01"), ("20250728091241", "2025-02-01"), ("20240128010133", "2024-01-01"), ("20230128200048", "2023-01-01"),
          ("20220124164359", "2022-01-01"), ("20250413153146", "2021-02-01"), ("20251123011721", "2020-05-01"), ("20180623114446", "2018-06-01")]
stamps = sorted({k.split("/")[2] for k, _ in store.ls("src/uk-ch/") if k.count("/") >= 3}); live = set()
for k, _ in store.ls(f"src/uk-ch/{stamps[-1]}/"):
    if k.endswith(".jl.gz"):
        for l in gzip.decompress(store.get(k)).decode().split("\n"):
            if l: live.add((json.loads(l).get("num") or "").strip().upper())
print("live companies", len(live), "as at", stamps[-1], flush=True); assert len(live) > 4_000_000
seen, c, after, read = live, Chunker("src/uk-gone/2026-12"), stamps[-1], []
for ts, day in COPIES:
    u = f"https://web.archive.org/web/{ts}id_/https://download.companieshouse.gov.uk/{F}{day}.zip"; s = time.time()
    for a in range(4):
        r = subprocess.run(["curl", "-sSLf", "--max-time", "3000", "-A", UA, "-o", "/tmp/c.zip", u], capture_output=True)
        if r.returncode == 0 and zipfile.is_zipfile("/tmp/c.zip"): break
        time.sleep(60 * (a + 1))
    else: print("not available", day, r.stderr[:120], flush=True); continue
    got, n = time.time() - s, 0; z = zipfile.ZipFile("/tmp/c.zip")
    with z.open(z.namelist()[0]) as fh:
        R = csv.reader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace")); H = {h.strip(): i for i, h in enumerate(next(R))}; g = lambda row, k: row[H[k]].strip() if k in H and H[k] < len(row) else ""
        for row in R:
            num = g(row, "CompanyNumber").upper()
            if not num or num in seen: continue
            seen.add(num); n += 1; prev = [x for x in (g(row, f"PreviousName_{i}.CompanyName") for i in range(1, 6)) if x]; sic = [x for x in (g(row, f"SICCode.SicText_{i}") for i in range(1, 5)) if x]
            c.add({k: v for k, v in {"num": num, "name": g(row, "CompanyName"), "cat": g(row, "CompanyCategory"), "status": g(row, "CompanyStatus"), "inc": g(row, "IncorporationDate"), "pc": g(row, "RegAddress.PostCode"),
                                     "a1": g(row, "RegAddress.AddressLine1"), "town": g(row, "RegAddress.PostTown"), "sic": sic, "prev": prev, "last": day, "gone_by": after}.items() if v})
    after = day; read.append(day); os.remove("/tmp/c.zip"); print(day, "left the register since", n, "download s", round(got), "total s", round(time.time() - s), flush=True)
c.close({"copies": read, "live": stamps[-1], "fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
