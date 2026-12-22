import subprocess, functools, bz2, json, collections, zipfile, csv, io
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
subprocess.run(["curl", "-sSL", "-A", UA, "-o", "/tmp/ic.zip", "https://offshoreleaks-data.icij.org/offshoreleaks/csv/full-oldb.LATEST.zip"])
z = zipfile.ZipFile("/tmp/ic.zip")
for n in z.namelist():
    if not n.endswith(".csv"): print("IC", n); continue
    r = csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8", errors="replace")); c = collections.defaultdict(collections.Counter); k = 0
    for x in r:
        k += 1
        for f in ("sourceID", "status", "rel_type", "link", "jurisdiction", "company_type", "valid_until", "node_type"):
            if f in x: c[f][(x[f] or "")[:70]] += 1
    print("IC", n, k, r.fieldnames)
    for f, v in c.items(): print("IC   ", f, len(v), v.most_common(45 if f in ("link", "rel_type") else 14))
subprocess.run("curl -sSL -A 'Mozilla/5.0' https://daten.offeneregister.de/de_companies_ocdata.jsonl.bz2 -o /tmp/de.bz2", shell=True)
C = collections.defaultdict(collections.Counter); n = 0; shown = 0
for line in bz2.open("/tmp/de.bz2", "rt", encoding="utf-8"):
    x = json.loads(line); n += 1
    if n > 600000: break
    a = x.get("all_attributes") or {}
    C["keys"].update(x.keys()); C["attr"].update(a.keys()); C["add"].update((a.get("additional_data") or {}).keys()); C["status"][x.get("current_status")] += 1; C["art"][a.get("_registerArt")] += 1; C["ret"][str(x.get("retrieved_at"))[:7]] += 1
    C["prevnames"][bool(x.get("previous_names"))] += 1; C["addr"][bool(x.get("registered_address"))] += 1
    for o in x.get("officers") or []: C["okeys"].update(o.keys()); C["oattr"].update((o.get("other_attributes") or {}).keys()); C["pos"][o.get("position")] += 1; C["otype"][o.get("type")] += 1; C["oend"][bool(o.get("end_date"))] += 1
print("DE", n)
for k, v in C.items(): print("DE", k, v.most_common(40))
