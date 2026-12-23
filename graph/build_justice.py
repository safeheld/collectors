"""Convictions, settlements and charges against companies, from the US Justice Department's own releases, into one list the live service reads: src/watchlists/justice.jl.gz
[date, authority, company as named, what happened, subjects, amount in dollars, link, title]. The same matter announced twice in a week is kept once per company. Prints counts only."""
import collections, datetime, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
from justice_rules import parties, money, KIND
st = collections.Counter(); K = {}
for k, _ in sorted(store.ls("src/notices/us_doj/")):
    if not re.search(r"/\d{4}\.jl\.gz$", k): continue
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        if not line: continue
        r = json.loads(line); st["releases"] += 1; P = parties(r["title"], r["text"])
        if not P: continue
        st["about_a_company"] += 1; amt = money(r["title"]) or money(r["text"][:900]); w = (datetime.date.fromisoformat(r["date"]) - datetime.date(1970, 1, 1)).days // 7
        for n, how in P:
            key = re.sub(r"\W", "", n.lower()); old = next((K[(key, x)] for x in (w, w - 1, w + 1) if (key, x) in K), None)
            row = [r["date"], "US Department of Justice", n, KIND[how], "; ".join((r.get("topics") or [])[:3]) or None, amt, r["url"], r["title"][:220]]
            if old is not None:
                if list(KIND.values()).index(row[3]) < list(KIND.values()).index(old[3]): old[3] = row[3]
                if (row[5] or 0) > (old[5] or 0): old[5] = row[5]
                st["same_matter"] += 1; continue
            K[(key, w)] = row; st[row[3]] += 1
R = sorted(K.values(), key=lambda r: r[0], reverse=True); st["companies"] = len({re.sub(r"\W", "", r[2].lower()) for r in R}); print("justice", len(R), dict(st), R[-1][0], R[0][0], flush=True)
if st["releases"] < 200_000: raise SystemExit("not all releases are held: the last good list stays")
store.put("src/watchlists/justice.jl.gz", gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in R).encode()))
