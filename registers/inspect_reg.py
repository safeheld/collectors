import csv, io, json, zipfile, urllib.request, collections, functools
print = functools.partial(print, flush=True); UA = {"User-Agent": "Buckingham-Intelligence/1.0"}
d = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=60))["data"]
urllib.request.urlretrieve(d["lei2"]["full_file"]["csv"]["url"], "/tmp/l.zip"); z = zipfile.ZipFile("/tmp/l.zip"); r = csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace"))
print("LF", [c for c in r.fieldnames if "Name" in c][:40]); C = collections.Counter(); ex = []; n = 0
for x in r:
    n += 1
    if n > 900000: break
    nm = x["Entity.LegalName"]; nl = not any("a" <= ch.lower() <= "z" for ch in nm); C["nonlatin"] += nl
    for k in ("Entity.OtherEntityNames.OtherEntityName.1", "Entity.TransliteratedOtherEntityNames.TransliteratedOtherEntityName.1"):
        if x.get(k): C[k[-20:], x.get(k + ".type"), nl] += 1
    if nl and len(ex) < 6 and x.get("Entity.TransliteratedOtherEntityNames.TransliteratedOtherEntityName.1"): ex.append((nm, x["Entity.TransliteratedOtherEntityNames.TransliteratedOtherEntityName.1"], x.get("Entity.OtherEntityNames.OtherEntityName.1"), x["Entity.LegalAddress.Country"]))
print("LF", n, C.most_common(20)); print("LF", ex)
