import subprocess, functools, collections, zipfile, csv, io
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
subprocess.run(["curl", "-sSL", "-A", UA, "-o", "/tmp/ic.zip", "https://offshoreleaks-data.icij.org/offshoreleaks/csv/full-oldb.LATEST.zip"])
z = zipfile.ZipFile("/tmp/ic.zip"); R = lambda n: csv.DictReader(io.TextIOWrapper(z.open(n), "utf-8", errors="replace"))
J = collections.Counter(); X = collections.Counter(); S = collections.Counter(); ruc = collections.Counter(); D = collections.Counter(); import re
for x in R("nodes-entities.csv"):
    J[(x["jurisdiction"], x["jurisdiction_description"])] += 1; S[x["status"]] += 1; ruc[(x["jurisdiction"], bool(x["ibcRUC"]))] += 1; X[(bool(x["original_name"]), bool(x["former_name"]), bool(x["address"]))] += 1; D[re.sub(r"\d", "9", x["incorporation_date"])] += 1
    if x["country_codes"]: X["cc"] += 1
print("IC J", J.most_common(130)); print("IC S", S.most_common(90)); print("IC R", ruc.most_common(30)); print("IC X", X.most_common(12)); print("IC D", D.most_common(9))
L = collections.Counter(); B = collections.Counter()
for x in R("relationships.csv"):
    if x["rel_type"] == "officer_of": L[(x["link"], x["status"])] += 1
    else: B[(x["rel_type"], x["link"])] += 1
print("IC L", [(a[0], a[1], n) for a, n in L.most_common(110)]); print("IC B", B.most_common(40))
