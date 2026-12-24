"""Finds one-word company names that the press reading leaves out although they can only mean the company, for a person to read and add to coined_names.json. Not a word, not a place, not a US surname
or first name (census file dist.all.last and the two first-name files of 1990, public domain), nearly always written with a capital. Prints names and how many accusing headlines carry them.
Usage: coined.py FOLDER-WITH-CENSUS-FILES FOLDER-OF-src/news_match"""
import collections, glob, gzip, json, os, re, sys
D = os.path.dirname(os.path.abspath(__file__)); W = json.load(open(os.path.join(D, "common_words.json"))); HAVE = set(json.load(open(os.path.join(D, "coined_names.json"))))
S = {l.split()[0].lower() for f in ("dist.all.last", "dist.female.first", "dist.male.first") for l in open(os.path.join(sys.argv[1], f))}; al, low, heard, acc = (collections.Counter() for _ in range(4))
for f in sorted(glob.glob(sys.argv[2] + "/news*/20*.jl.gz")):
    for l in gzip.open(f, "rt"):
        x = json.loads(l)
        for name, lang, a, b, c in x.get("t", []):
            if " " not in name: al[name] += a; heard[name] += b; low[name] += c
        for r in x.get("r", []): acc[r[1]] += " " not in r[1]
for n, k in sorted(((n, k) for k, n in acc.items() if n >= 5), reverse=True):
    if re.match(r"[a-z]", k) and len(k) >= 4 and heard[k] < 0.3 * al[k] and low[k] <= 0.08 * al[k] and k not in W["place"] and not W["w"].get(k) and k not in S and k not in HAVE: print(k, n, "heard", heard[k])
