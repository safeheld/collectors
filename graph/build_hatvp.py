"""hatvp-v1: who leads the companies, associations and firms that lobby the French government and parliament: the register of the High Authority for Transparency in Public Life (HATVP), one file, new every day, open licence (Etalab):
https://www.hatvp.fr/agora/opendata/agora_repertoire_opendata.json   ("Ces documents sont publiés sous la licence ouverte Etalab", https://www.hatvp.fr/open-data/ ). Every body states its leaders with their post, and its French company number.
Kept: name, number, town, website, kind, leaders with their post, since when it is registered. Not kept: telephone, e-mail, street, the lobbyists employed. A leader's key is name and company, for the file gives no birth date.
Prints counts only.   Usage: build_hatvp.py [file] [test]"""
import collections, json, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); URL = "https://www.hatvp.fr/agora/opendata/agora_repertoire_opendata.json"; PAGE = "https://www.hatvp.fr/fiche-organisation/?organisation="
D = json.loads(open(ARGS[0], "rb").read() if ARGS else curl(URL, 1200)); D = D["publications"] if isinstance(D, dict) else D
if not TEST and len(D) < 3000: raise SystemExit(f"only {len(D)} bodies: nothing written")
ROLE = [(r"president[e]?[ -]*(?:et )?directeur general|\bpdg\b|p\.d\.g|president directeur|presidente directrice", "Chairman and chief executive"), (r"directeur general delegue|directrice generale deleguee|directeur general adjoint|directrice generale adjointe", "Deputy chief executive"), (r"directeur general|directrice generale|\bceo\b|chief executive|\bdg\b", "Chief executive"),
        (r"vice[- ]*president", "Vice-chairman"), (r"co[- ]*president", "Co-chairman"), (r"president", "Chairman or president"), (r"gerant", "Manager"), (r"membre du directoire", "Member of the management board"), (r"administrat(?:eur|rice)", "Director"), (r"secretaire general", "Secretary general"), (r"delegue[e]? general", "Managing director of the association"),
        (r"tresorier", "Treasurer"), (r"secretaire", "Secretary"), (r"membre du (?:bureau|conseil)", "Board member"), (r"directeur|directrice", "Director of the office or department")]
def role(q): k = " ".join(norm(q)).lower(); return next((e for p, e in ROLE if re.search(p, k)), "Leader named in the register")
W = writer("hatvp-v1"); seen = set(); day = lambda s: re.sub(r"^(\d\d)/(\d\d)/(\d{4}).*", r"\3-\2-\1", s or "") or None
for p in D:
    t, n = p.get("typeIdentifiantNational"), re.sub(r"\W", "", str(p.get("identifiantNational") or "")).upper(); L = p.get("dirigeants") or []; st["bodies"] += 1; name = clean(p.get("denomination"))
    if not n or not name: st["without a number"] += 1; continue
    sch = {"SIREN": "FR-SIREN", "RNA": "FR-RNA"}.get(t, "FR-HATVP"); b = company_bid(sch, n); st["bodies with " + sch] += 1; cat = (p.get("categorieOrganisation") or {}).get("label") or ""; st["companies"] += cat.startswith("Société")
    ev = {"src": "fr-hatvp", "seen": DAY, "url": PAGE + n, "as_of": day(p.get("dateCreation"))}; web = re.sub(r"^https?://|/$", "", (p.get("lienSiteWeb") or "").lower())
    if b not in seen: seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "ids": [f"{sch}:{n}"], "country": "FR" if sch != "FR-HATVP" else None, "city": clean(p.get("ville")).title(), "website": web if "." in web else None, "note": "Registered to lobby the French state", "ev": ev})); W.put("ids", b, {"id": f"{sch}:{n}", "bid": b, "method": "official_id"})
    ok = 0
    for x in L:
        nom, pren, q = clean(x.get("nom")), clean(x.get("prenom")), clean(x.get("fonction"))
        if len(norm(nom)) < 1 or not pren: st["leaders without a full name, left out"] += 1; continue
        k = person_bid(f"FR-PERSON-LOCAL:{n}|{' '.join(norm(nom))}|{' '.join(norm(pren))}")   # build_fr.py's key for a person without a birth date
        if k not in seen: seen.add(k); W.put("entities", k, {"bid": k, "kind": "person", "name": f"{pren.title()} {nom.title()}", "method": "unresolved_local", "ev": ev}); st["people"] += 1
        ok += 1; st[role(q)] += 1; link(W, {"from": k, "to": b, "type": "officer_of", "role": role(q), "role_local": q or None, "as_of": ev["as_of"], "status": "active", "basis": "source_states", "conf": .9, "method": "unresolved_local", "ev": ev})
    st["bodies with a named leader"] += bool(ok); st["companies with a named leader"] += bool(ok) and cat.startswith("Société")
W.close(dict(st))
