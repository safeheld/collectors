import subprocess, functools, csv, collections
print = functools.partial(print, flush=True)
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; B = "https://www.data.gov.cy/sites/default/files/"
for f in ("organisations_104.csv", "organisation_officials_90.csv"): subprocess.run(["curl", "-sSL", "--retry", "5", "-A", UA, "-o", "/tmp/" + f, B + f])
C = collections.defaultdict(collections.Counter); ids = collections.Counter(); st = collections.defaultdict(set)
for r in csv.DictReader(open("/tmp/organisations_104.csv", encoding="utf-8-sig", errors="replace", newline="")):
    for k in ("ORGANISATION_TYPE_CODE", "ORGANISATION_TYPE", "ORGANISATION_SUB_TYPE", "NAME_STATUS_CODE", "NAME_STATUS", "ORGANISATION_STATUS"): C[k][r[k]] += 1
    k = (r["ORGANISATION_TYPE_CODE"], r["REGISTRATION_NO"]); ids[k] += 1; st[k].add(r["NAME_STATUS"])
    C["date"][(r["REGISTRATION_DATE"] or "")[:3]] += 1
for k, v in C.items(): print("CY", k, v.most_common(40))
print("CY several names", sum(1 for v in ids.values() if v > 1), len(ids), collections.Counter(tuple(sorted(st[k])) for k, v in ids.items() if v > 1).most_common(8), "one name", collections.Counter(tuple(sorted(st[k])) for k, v in ids.items() if v == 1).most_common(6))
print("CY pos", collections.Counter(r["OFFICIAL_POSITION"] for r in csv.DictReader(open("/tmp/organisation_officials_90.csv", encoding="utf-8-sig", errors="replace", newline=""))).most_common(30))
