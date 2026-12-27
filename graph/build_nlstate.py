"""nlstate-v1: who runs the companies the Dutch State owns shares in (railways, Schiphol, TenneT, Gasunie, KLM, Air France-KLM, the port of Rotterdam, the public banks, the lotteries): every director and supervisory board member with the post,
and the State's exact share, from the Ministry of Finance's yearly report on State holdings (Jaarverslag Beheer Staatsdeelnemingen), annex to a letter to Parliament: https://zoek.officielebekendmakingen.nl/blg-1204510.pdf (year 2024).
Licence: works of the Dutch government are free to reuse unless reserved (Copyright Act, article 15b); the ministry's own site puts its texts under CC0 1.0: https://www.rijksoverheid.nl/copyright . No reservation stands in the report.
For 2025 the minister sent a letter without these tables (June 2026), so this stays the newest. The tables list everyone who served at some time in 2024, those who left included (Schiphol: two chief executives), so a post is written as stated on that date, and as ended where the table gives the day. Pay is not kept. Needs pdftotext. Prints counts only.
Usage: build_nlstate.py [report as text from pdftotext -layout] [test]"""
import collections, os, re, subprocess, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames
st = collections.Counter(); URL = "https://zoek.officielebekendmakingen.nl/blg-1204510.pdf"; ASOF = "2024-12-31"
t = open(ARGS[0], encoding="utf-8").read() if ARGS else subprocess.run(["pdftotext", "-layout", "-", "-"], input=curl(URL, 300), capture_output=True).stdout.decode("utf-8", "replace")
L = t.replace("\f", "\n").split("\n"); C = []; cur = None
TITLE = r"(?:dhr|mw|mevr|hr|dr|ir|drs|mr|prof|ing)\."
for n, l in enumerate(L):
    m = re.match(r"\s*Naam deelneming\s{2,}(\S.*?)\s*$", l)
    if m:
        name = m[1]; k = n + 1   # a long name goes on on the next line
        while k < len(L) and L[k].strip() and not re.match(r"\s*(Bedrijfssector|Vestigingsplaats|Deelneming|Website|Belang)", L[k]) and re.match(r"\s{25,}\S", L[k]): name += (" " if not name.endswith("-") else "") + L[k].strip(); k += 1
        cur = {"name": clean(re.sub(r"-\s(?=[a-z])", "", name)), "people": [], "pct": None, "votes": None, "city": None}; C.append(cur); table = False; continue
    if not cur: continue
    m = re.match(r"\s*Vestigingsplaats\s{2,}(\S.*?)\s*$", l)
    if m: cur["city"] = m[1]
    m = re.match(r"\s*Belang (?:Nederlandse staat|staat|van de staat).*?(\d+(?:,\d+)?)\s?%(?:.*?stemrecht:?\s*(\d+(?:,\d+)?)\s?%)?", l)
    if m: cur["pct"] = float(m[1].replace(",", ".")); cur["votes"] = float(m[2].replace(",", ".")) if m[2] else None
    if re.match(r"\s*Naam\s+Functie", l): table, organ = True, next((x.strip() for x in reversed(L[max(0, n - 4):n]) if re.match(r"\s*[A-Z][A-Za-z\- ]{4,60}(?:\s{3,}|$)", x)), ""); continue
    if table:
        m = re.match(rf"^\s{{0,9}}((?:{TITLE}\s*)+)(\S.*?)\s{{2,}}(\S.*?)(?:\s{{2,}}.*)?$", l)
        w = re.match(r"^\s{0,9}([A-Z][\w\- ']{2,24}?)(?:\s{3,}(\S.*?))?(?:\s{2,}[\d.*\- ]+)?\s*$", l) if cur["people"] and n - cur["people"][-1][3] == 1 else None
        if w and re.fullmatch(r"(?:[A-Z][a-z]?\.\s?)+(?:van|de|der|den|ter|ten|\s)*", cur["people"][-1][0]): x = cur["people"][-1]; x[0] = clean(x[0] + " " + w[1]); x[1] = clean(f"{x[1]} {w[2] or ''}"); x[3] = n; continue   # the surname stands on the next line
        if m: cur["people"].append([clean(m[2]).rstrip("*"), clean(m[3]), re.split(r"\s{3,}", organ)[0], n])
        d = re.match(r"^\s{0,40}\(?(tot|t/m|per|sinds|vanaf)\s+(\d{1,2})-(\d{1,2})-(20\d\d)\)?", l) if cur["people"] and n - cur["people"][-1][3] <= 3 else None
        if d: cur["people"][-1].append(("to" if d[1] in ("tot", "t/m") else "from", f"{d[4]}-{int(d[3]):02d}-{int(d[2]):02d}")); cur["people"][-1][3] = n; continue
        if m: pass
        elif re.match(r"\s*(Toelichting|\*|Bedragen|Jaarverslag|Financi|Totaal)", l): table = "Jaarverslag" in l and table
        elif cur["people"] and re.match(r"^\s{20,45}\S", l) and l.strip() and n - cur["people"][-1][3] <= 2: cur["people"][-1][1] = clean(cur["people"][-1][1] + " " + re.split(r"\s{3,}", l.strip())[0]); cur["people"][-1][3] = n
C = [c for c in C if c["people"] or c["pct"]]
if not TEST and len(C) < 25: raise SystemExit(f"only {len(C)} companies: nothing written")
POST = [(r"^ceo|bestuursvoorzitter|voorzitter (?:van de )?(?:raad van bestuur|rvb|directie|hoofddirectie)|president[- ]+directeur|algemeen directeur|\bceo\b", "Chief executive"), (r"\bcfo\b|financieel", "Chief financial officer"), (r"\bcoo\b", "Chief operating officer"), (r"\bcro\b|\bcto\b|\bcco\b|\bcio\b|\bchro\b|chief ", "Member of the management board"), (r"vice-?\s?voorzitter", "Deputy chairman of the supervisory board"), (r"^chair of the air france", "Chairman"),
        (r"^voorzitter(?!.*commissie)|voorzitter (?:van de )?(?:rvc|raad van commissarissen)", "Chairman of the supervisory board"), (r"commissaris|lid (?:van de )?(?:rvc|raad van commissarissen)|voorzitter .*commissie|lid .*commissie", "Supervisory board member"), (r"directeur|lid (?:van de )?(?:rvb|raad van bestuur|directie)|bestuurder|statutair", "Member of the management board"), (r"board|member|chair|representative", "Director")]
def post(q, organ):
    k = q.lower(); r = next((e for p, e in POST if re.search(p, k)), None); o = organ.lower()
    if not r or r == "Supervisory board member" and re.search(r"raad van bestuur|directie", o) and "commiss" not in o: r = "Supervisory board member" if "commiss" in o else "Member of the management board"
    return "Chairman of the management board" if r == "Chairman of the supervisory board" and re.search(r"raad van bestuur|directie", o) and "commiss" not in o else r
N = leinames.load({(c, x["name"]) for x in C for c in ("NL", "FR")}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("nlstate-v1"); seen = set(); ev = {"src": "nl-state-holdings", "seen": DAY, "as_of": ASOF, "url": URL}
state = company_bid("GOV-BODY", "NL|NEDERLANDSE STAAT"); W.put("entities", state, {"bid": state, "kind": "company", "name": "State of the Netherlands", "country": "NL", "legal_form": "State", "ev": ev})
for c in C:
    hit = N.find("NL", c["name"]) or N.find("FR", c["name"]); b = of(hit[0]) if hit else foreign.bid("NL", None, c["name"])[0]; st["companies"] += 1; st["companies joined to their LEI"] += bool(hit); st["companies with named people"] += bool(c["people"])
    W.put("entities", b, no({"bid": b, "kind": "company", "name": c["name"], "country": N.info[hit[0]][1] if hit else "NL", "city": c["city"], "ids": [f"LEI:{hit[0]}"] if hit else None, "identity": None if hit else "unresolved", "ownership_kind": "owned in part or whole by the State", "ev": ev}))
    if c["pct"]: big = c["pct"] >= 25; st["shares of the State"] += 1; link(W, {"from": state, "to": b, "type": "controls" if big else "holds_shares", "role": "Shareholder", "share_pct": c["pct"] if big else None, "pct": None if big else c["pct"], "votes_band": f"{c['votes']:g}%" if c["votes"] else None, "as_of": ASOF, "status": "active", "basis": "source_states", "conf": .95 if hit else .8, "method": "register_record", "ev": ev})
    done = set()
    for n, q, organ, _, *when in c["people"]:
        when = dict(when); n = re.sub(r"\s+(?:Vice)?[Vv]oorzitter$", "", n)
        k = " ".join(norm(n))
        if len(norm(n)) < 2 or (k, post(q, organ)) in done: continue
        done.add((k, post(q, organ))); x = person_bid(f"NL-PERSON-LOCAL:{b}|{k}")
        if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": n, "name_note": "initials and surname, as the report writes it", "method": "unresolved_local", "ev": ev}); st["people"] += 1
        st["posts"] += 1; st["with the day they left"] += "to" in when; st[post(q, organ)] += 1; link(W, {"from": x, "to": b, "type": "officer_of", "role": post(q, organ), "role_local": q[:120], "from_date": when.get("from"), "to_date": when.get("to"), "as_of": ASOF, "status": "ended" if when.get("to") else "stated_on_date", "basis": "source_states", "conf": .8, "method": "unresolved_local", "ev": ev})
W.close(dict(st))
