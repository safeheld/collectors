import subprocess, collections, json, functools
import xml.etree.ElementTree as ET
print = functools.partial(print, flush=True)
def g(u, t=60):
    r = subprocess.run(["curl", "-sSL", "--compressed", "--connect-timeout", "20", "--max-time", str(t), "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-w", "\n%{http_code}", u], capture_output=True); b, _, c = r.stdout.rpartition(b"\n"); return c.decode(), b, r.stderr.decode()[:120]
c, b, e = g("https://www.international.gc.ca/world-monde/assets/office_docs/international_relations-relations_internationales/sanctions/sema-lmes.xml"); print("CA", c, len(b), e)
try: y = ET.fromstring(b); print("CA", y.tag, collections.Counter(e.tag for e in y.iter()).most_common(14))
except Exception as x: print("CA", x, b[:200])
for u in ("https://gels-avoirs.dgtresor.gouv.fr/ApiPublic/api/v1/publication/derniere-publication-fichier-json", "https://gels-avoirs.dgtresor.gouv.fr/", "https://webgate.ec.europa.eu/fsd/fsf/public/files/csvFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw", "https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw", "https://data.europa.eu/api/hub/search/datasets/consolidated-list-of-persons-groups-and-entities-subject-to-eu-financial-sanctions", "https://www.finanssivalvonta.fi/", "https://www.sanctionsmap.eu/api/v1/data", "https://www.sanctionsmap.eu/api/v1/regime"):
    c, b, e = g(u, 45); print("EU", u, c, len(b), b[:160], e)
c, b, e = g("https://www.sesam.search.admin.ch/sesam-search-web/pages/downloadXmlGesamtliste.xhtml?lang=en&action=downloadXmlGesamtlisteAction", 280); print("CH", c, len(b), e)
x = ET.fromstring(b); print("CH root", x.tag, x.attrib, collections.Counter(e.tag for e in x))
t = next(x.iter("target")); print("CH target", t.attrib, [(e.tag, e.attrib) for e in t][:8])
c, k = collections.Counter(), collections.Counter()
for t in x.iter("target"):
    ms = t.findall("modification"); ms.sort(key=lambda m: m.get("effective-date") or m.get("enactment-date") or m.get("publication-date") or ""); c[(ms[-1].get("modification-type") if ms else None)] += 1; k[tuple(sorted({e.tag for e in t}))] += 1
print("CH last modification", c, "attrs", ms[-1].attrib if ms else None); print("CH kids", k.most_common(6))
