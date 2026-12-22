"""The other names of LEI holders, from the GLEIF golden copy: the English or romanised name of a company registered in another script,
trading names and previous legal names. Each becomes a further name of the same company, so a search or a trade record that uses it
finds the company. Prints counts only."""
import collections, csv, gzip, io, json, os, sys, time, unicodedata, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
UA = {"User-Agent": "Buckingham-Intelligence/1.0"}; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); BID = {}
latin = lambda s: sum(ch.isalpha() and ord(ch) < 0x250 or 0x1E00 <= ord(ch) <= 0x1EFF for ch in unicodedata.normalize("NFKC", s)) >= 0.6 * max(1, sum(ch.isalpha() for ch in s))
for i in range(NS):   # LEI holders filed under a national number
    d = store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"id":"LEI:' in line or '"id": "LEI:' in line:
            r = json.loads(line); v = r["id"][4:]
            if r["bid"] != company_bid("LEI", v): BID[v] = r["bid"]
print("under a national number", len(BID), flush=True)
u = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=60))["data"]["lei2"]["full_file"]["csv"]["url"]
urllib.request.urlretrieve(u, "/tmp/lei.zip"); z = zipfile.ZipFile("/tmp/lei.zip"); W = Writer("znames-v1", ["entities"])
O, T = "Entity.OtherEntityNames.OtherEntityName.%d", "Entity.TransliteratedOtherEntityNames.TransliteratedOtherEntityName.%d"
for x in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")):
    legal = " ".join((x["Entity.LegalName"] or "").split()); st["lei"] += 1; got = []
    for k in range(1, 6):
        for f in (O, T):
            v = " ".join((x.get(f % k) or "").split()); t = x.get((f % k) + ".type") or ""
            if v and v != legal: got.append((v, t))
    if not got or not legal: continue
    foreign_script = not latin(legal); have = {" ".join(norm(legal))} if not foreign_script else set(); lat = [(v, t) for v, t in got if latin(v) and len("".join(norm(v))) >= 2]; out = []
    if foreign_script:
        en = next((v for want in ("ALTERNATIVE_LANGUAGE_LEGAL_NAME", "PREFERRED_ASCII", "AUTO_ASCII", "") for v, t in lat if t.startswith(want) and t != "PREVIOUS_LEGAL_NAME"), None)
        if en: out.append((en, "en")); have.add(" ".join(norm(en))); st["english"] += 1
        else: st["other_script_without_latin_name"] += 1
    for v, t in lat:
        n = " ".join(norm(v))
        if n in have: continue
        have.add(n); a = "former" if t == "PREVIOUS_LEGAL_NAME" else "trading" if t.startswith("TRADING") else "other"; out.append((v, a)); st[a] += 1
    b = BID.get(x["LEI"]) or company_bid("LEI", x["LEI"]); shown = next((v for v, a in out if a == "en"), legal)
    for v, a in out[:8]: W.put("entities", b, {"bid": b, "kind": "company", "name": v, "alias": a, **({"legal": shown} if a != "en" else {"legal": legal}), "country": x["Entity.LegalJurisdiction"] or x["Entity.LegalAddress.Country"], "ev": {"src": "gleif", "seen": DAY}})
print("other names", dict(st), flush=True); W.close(dict(st))
