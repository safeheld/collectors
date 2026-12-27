"""nldir-v1: directors and supervisory board members of companies listed in the Netherlands, from the register in which each of them must report the shares they hold (Financial Supervision Act, article 5.48), kept by the markets authority AFM; one whole
file, new every day. https://www.afm.nl/nl-nl/sector/registers/meldingenregisters/bestuurders-commissarissen   AFM allows its information to be copied and passed on, in whole or part, with express mention of the AFM as source
(https://www.afm.nl/nl-nl/over-de-afm/over-deze-website). The file gives day, company and name (initials and surname). It does not say when a person leaves, so a report of the last three years is written as stated on its date, an older one as
historic, as build_seinsider.py does. Prints counts only.   Usage: build_nldir.py [file] [test]"""
import collections, csv, io, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames; from whoiswhat import FORM
st = collections.Counter(); URL = "https://www.afm.nl/nl-nl/sector/registers/meldingenregisters/bestuurders-commissarissen"
raw = open(ARGS[0], "rb").read() if ARGS else curl("https://www.afm.nl/export.aspx?type=1b934036-12ad-4950-9773-31361d5adbd9&format=csv", 600); L = {}; FIRST = {}
for r in csv.DictReader(io.StringIO(raw.decode("cp1252", "replace"), newline=""), delimiter=";"):
    d, co, who = (r["Datum meldingsplicht"] or "")[:10], clean(r["Uitgevende instelling"]), clean(r["Meldingsplichtige"]); st["reports"] += 1
    if not re.match(r"20\d\d-", d) or not co or not who: st["empty lines"] += 1; continue
    if FORM.search(who) and not re.match(r"^(?:[A-Z]\.){1,5}", who): st["reports by a firm, left out"] += 1; continue
    k = (co, " ".join(norm(who))); FIRST[k] = min(d, FIRST.get(k, d))
    if d >= L.get(k, ("",))[0]: L[k] = (d, who)
if not TEST and len(L) < 1000: raise SystemExit(f"too few: {dict(st)}: nothing written")
CO = {co for co, _ in L}; N = leinames.load({(c, co) for co in CO for c in ("NL", "GB", "BE", "LU", "DE", "FR", "IT")}); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("nldir-v1"); seen = set(); B = {}
since = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 3 * 365 * 86400))
for co in sorted(CO):
    r = N.find("NL", co) or next((x for x in (N.find(c, co) for c in ("GB", "BE", "LU", "DE", "FR", "IT")) if x), None); b = B[co] = of(r[0]) if r else foreign.bid("NL", None, co)[0]; st["companies joined to their LEI" if r else "companies by name only"] += 1
    W.put("entities", b, no({"bid": b, "kind": "company", "name": co, "country": N.info[r[0]][1] if r else "NL", "ids": [f"LEI:{r[0]}"] if r else None, "identity": None if r else "unresolved", "listed_note": "Shares traded on a Dutch market", "ev": {"src": "nl-afm-directors", "seen": DAY, "url": URL}}))
now = set()
for (co, k), (d, who) in sorted(L.items()):
    b = B[co]; x = person_bid(f"NL-PERSON-LOCAL:{b}|{k}"); ev = {"src": "nl-afm-directors", "seen": DAY, "url": URL, "as_of": d}; on = d >= since   # the key build_nlhold.py gives a person who also reports 3% or more
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": who, "name_note": "initials and surname, as the register writes it", "method": "unresolved_local", "ev": ev}); st["people"] += 1
    st["on the board by a report of the last three years" if on else "older reports, kept as history"] += 1; on and now.add(b)
    link(W, {"from": x, "to": b, "type": "officer_of", "role": "Director or supervisory board member", "from_date": None, "first_reported": FIRST[(co, k)], "as_of": d, "status": "stated_on_date" if on else "historic", "basis": "source_states", "conf": .9 if on else .6, "method": "unresolved_local", "ev": ev})
st["companies with a named director, last three years"] = len(now); W.close(dict(st))
