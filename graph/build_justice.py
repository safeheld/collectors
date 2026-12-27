"""Convictions, settlements and charges against companies, from the US Justice Department's own releases, into one list the live service reads: src/watchlists/justice.jl.gz
[date, authority, company as named, what happened, subjects, amount, link, title, currency, number of companies the amount is shared between]. The same matter announced twice in a week is kept once per company. Prints counts only."""
import collections, datetime, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
from justice_rules import parties, uk_case, uk_agency, money, KIND
OVERVIEW = re.compile(r"^(?:Justice Department|Department of Justice|DOJ).{0,3} (?:Investigation|Efforts?|Work|Initiative) in(?:to|volving)?\b.*\bResults? in\b|\b(?:Year in Review|Fact Sheet|Year-End Review|Annual Report)\b", re.I)   # a look back over many cases: its total is nobody's own penalty
st = collections.Counter(); K = {}; RANK = list(KIND.values())
def add(r, authority, n, how, amt, date=None, title=None, cur="USD", among=1):
    d = date or r["date"]; w = (datetime.date.fromisoformat(d) - datetime.date(1970, 1, 1)).days // 7; key = re.sub(r"\W", "", n.lower()); old = next((K[(key, x)] for x in (w, w - 1, w + 1) if (key, x) in K), None)
    row = [d, authority, n, KIND[how], "; ".join((r.get("topics") or [])[:3]) or None, amt, r["url"], (title or r["title"])[:220], cur, among]
    if old is not None:
        if RANK.index(row[3]) < RANK.index(old[3]): old[3] = row[3]
        if (row[5] or 0) > (old[5] or 0): old[5], old[8], old[9] = row[5], cur, among
        st["same_matter"] += 1
    else: K[(key, w)] = row; st[row[3]] += 1; st[authority] += 1
for k, _ in sorted(store.ls("src/notices/us_doj/")):
    if not re.search(r"/\d{4}\.jl\.gz$", k): continue
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        if not line: continue
        r = json.loads(line); st["releases"] += 1; P = parties(r["title"], r["text"]) if not OVERVIEW.search(r["title"]) else []
        if P: amt = money(r["title"]) or money(r["text"][:900])
        for n, how in P: add(r, "US Department of Justice", n, how, amt, among=len({re.sub(r"[^a-z]", "", x[0].lower())[:9] for x in P}))
for line in gzip.decompress(store.get("src/notices/uk_gov/enforcement.jl.gz") or gzip.compress(b"")).decode().split("\n"):
    if not line: continue
    r = json.loads(line); st["uk_releases"] += 1
    if r["kind"] == "sfo_case":
        for n, how, d, amt, t in uk_case(r): add(r, r["authority"], n, how, amt, d, t, "GBP")
    elif r["authority"] == "UK Serious Fraud Office":
        if re.search(r"penalt|secures £|deferred|agreement|convict", r["title"], re.I) and not re.search(r"award|fraudster|director|counsel", r["title"], re.I):
            for n, how in parties(r["title"], r["text"], True): add(r, r["authority"], n, how, money(r["title"]) or money(r["text"][:1200]), cur="GBP")
    else:
        P = uk_agency(r["authority"], r["title"], r["text"])
        for n, how in P: add(r, r["authority"], n, how, None if how == "w" else money(r["title"]) or money(r["text"][:1500]), cur="GBP", among=len(P))
for line in gzip.decompress(store.get("src/notices/regulator_actions.jl.gz") or gzip.compress(b"")).decode().split("\n"):   # financial regulators' own lists (registers/regulator_actions.py)
    if line: r = json.loads(line); K.setdefault((re.sub(r"\W", "", r[2].lower()), r[1], r[0]), r); st[r[1]] += 1
R = sorted(K.values(), key=lambda r: r[0], reverse=True); st["companies"] = len({re.sub(r"\W", "", r[2].lower()) for r in R}); print("justice", len(R), dict(st), R[-1][0], R[0][0], flush=True)
if st["releases"] < 200_000: raise SystemExit("not all releases are held: the last good list stays")
store.put("src/watchlists/justice_new.jl.gz", gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in R).encode()))
old = len(gzip.decompress(store.get("src/watchlists/justice.jl.gz") or gzip.compress(b"")).decode().split("\n"))
if 0.98 * old <= len(R) <= 1.03 * old + 5: store.put("src/watchlists/justice.jl.gz", gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in R).encode())); print("live list replaced", old, len(R))
else: print("held for a check before it goes live", old, len(R))   # a day adds a handful; a jump means the reading changed
