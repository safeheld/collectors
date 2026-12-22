import functools; print = functools.partial(print, flush=True)
import urllib.request, collections, time, json
import xml.etree.ElementTree as ET
UA={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def g(u, n=None, T=3):
    for t in range(T):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60); return r.read(n) if n else r.read()
        except Exception as e: x = e; time.sleep(8)
    raise x
x = ET.fromstring(g("https://www.sesam.search.admin.ch/sesam-search-web/pages/downloadXmlGesamtliste.xhtml?lang=en&action=downloadXmlGesamtlisteAction"))
print("CH root", x.tag, x.attrib, collections.Counter(e.tag for e in x))
t = next(x.iter("target")); print("CH target", t.attrib, [(e.tag, e.attrib) for e in t][:8])
c, k = collections.Counter(), collections.Counter()
for t in x.iter("target"):
    ms = t.findall("modification"); ms.sort(key=lambda m: m.get("effective-date") or m.get("enactment-date") or m.get("publication-date") or ""); c[(ms[-1].get("modification-type") if ms else None)] += 1; k[tuple(sorted({e.tag for e in t}))] += 1
print("CH last modification", c, "attrs", ms[-1].attrib if ms else None); print("CH kids", k.most_common(6))
ent = next(e for e in x.iter("entity")); print("CH entity", [(e.tag, e.attrib) for e in ent.iter()][:25])
b = g("https://www.international.gc.ca/world-monde/assets/office_docs/international_relations-relations_internationales/sanctions/sema-lmes.xml"); y = ET.fromstring(b); print("CA", len(b), y.tag, collections.Counter(e.tag for e in y.iter()).most_common(14))
for u in ("https://gels-avoirs.dgtresor.gouv.fr/ApiPublic/api/v1/publication/derniere-publication-fichier-json", "https://gels-avoirs.dgtresor.gouv.fr/ApiPublic/api/v1/publication/derniere-publication-flux-json", "https://www.tresor.economie.gouv.fr/services-aux-entreprises/sanctions-economiques", "https://webgate.ec.europa.eu/fsd/fsf/public/files/csvFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw", "https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw", "https://data.europa.eu/api/hub/search/datasets/consolidated-list-of-persons-groups-and-entities-subject-to-eu-financial-sanctions", "https://www.bundesbank.de/", "https://finanssivalvonta.fi/"):
    try: d = g(u, 300, 1); print("EU", u, len(d), d[:200])
    except Exception as e: print("EU", u, repr(e)[:140])
