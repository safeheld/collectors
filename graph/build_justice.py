"""Convictions, settlements and charges against companies, from the US Justice Department's own releases, into one list the live service reads: src/watchlists/justice.jl.gz
[date, authority, company as named, what happened, subjects, amount in dollars, link, title]. The same matter announced twice in a week is kept once per company. Prints counts only."""
import collections, datetime, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
from justice_rules import parties, uk_case, money, KIND
st = collections.Counter(); K = {}; RANK = list(KIND.values())
def add(r, authority, n, how, amt, date=None, title=None, cur="USD"):
    d = date or r["date"]; w = (datetime.date.fromisoformat(d) - datetime.date(1970, 1, 1)).days // 7; key = re.sub(r"\W", "", n.lower()); old = next((K[(key, x)] for x in (w, w - 1, w + 1) if (key, x) in K), None)
    row = [d, authority, n, KIND[how], "; ".join((r.get("topics") or [])[:3]) or None, amt, r["url"], (title or r["title"])[:220], cur]
    if old is not None:
        if RANK.index(row[3]) < RANK.index(old[3]): old[3] = row[3]
        if (row[5] or 0) > (old[5] or 0): old[5], old[8] = row[5], cur
        st["same_matter"] += 1
    else: K[(key, w)] = row; st[row[3]] += 1; st[authority] += 1
for k, _ in sorted(store.ls("src/notices/us_doj/")):
    if not re.search(r"/\d{4}\.jl\.gz$", k): continue
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        if not line: continue
        r = json.loads(line); st["releases"] += 1; P = parties(r["title"], r["text"])
        if P: amt = money(r["title"]) or money(r["text"][:900])
        for n, how in P: add(r, "US Department of Justice", n, how, amt)
for line in gzip.decompress(store.get("src/notices/uk_gov/enforcement.jl.gz") or gzip.compress(b"")).decode().split("\n"):
    if not line: continue
    r = json.loads(line); st["uk_releases"] += 1
    if r["kind"] == "sfo_case":
        for n, how, d, amt, t in uk_case(r): add(r, r["authority"], n, how, amt, d, t, "GBP")
    elif r["authority"] != "UK Competition and Markets Authority" or re.search(r"fine|penalt|guilty|disqualif|admit", r["title"], re.I):
        P = parties(r["title"], r["text"], True)
        for n, how in P: add(r, r["authority"], n, how, money(r["title"]) or money(r["text"][:1200]), cur="GBP")
R = sorted(K.values(), key=lambda r: r[0], reverse=True); st["companies"] = len({re.sub(r"\W", "", r[2].lower()) for r in R}); print("justice", len(R), dict(st), R[-1][0], R[0][0], flush=True)
if st["releases"] < 200_000: raise SystemExit("not all releases are held: the last good list stays")
store.put("src/watchlists/justice_new.jl.gz", gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in R).encode()))
