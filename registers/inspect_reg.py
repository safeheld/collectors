import subprocess, collections, functools
import xml.etree.ElementTree as ET
print = functools.partial(print, flush=True)
for t in range(10):
    b = subprocess.run(["curl", "-sS", "--max-time", "280", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "https://www.sesam.search.admin.ch/sesam-search-web/pages/downloadXmlGesamtliste.xhtml?lang=en&action=downloadXmlGesamtlisteAction"], capture_output=True).stdout
    if b.rstrip().endswith(b"</swiss-sanctions-list>"): break
x = ET.fromstring(b); print("CH root", x.attrib, collections.Counter(e.tag for e in x))
T = list(x.iter("target")); print("CH targets", len(T), "ids", len({t.get("ssid") for t in T}))
N = [t for t in T if not t.findall("modification")]; print("CH none", len(N), collections.Counter(tuple(sorted({e.tag for e in t})) for t in N).most_common(5), collections.Counter(tuple(sorted({e.tag for e in t.iter()}))[:0] for t in N).most_common(1))
for t in N[:2]: print("CH none ex", t.attrib, [(e.tag, dict(e.attrib)) for e in t.iter()][:30])
M = [t for t in T if t.findall("modification")]
for t in M[:2]: print("CH mod ex", t.attrib, [(e.tag, dict(e.attrib)) for e in t][:12])
print("CH kinds none", collections.Counter(e.tag for t in N for e in t if e.tag in ("individual", "entity", "object")), "mod", collections.Counter(e.tag for t in M for e in t if e.tag in ("individual", "entity", "object")))
