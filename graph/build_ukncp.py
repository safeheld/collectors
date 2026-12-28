"""ukncp-v1: complaints that a company broke the international standard for responsible business (OECD Guidelines for Multinational Enterprises: human rights, labour, environment, bribery), as the United Kingdom's National Contact Point published them, with its finding.
Source: GOV.UK, collection "UK National Contact Point statements", read through GOV.UK's own content interface; Open Government Licence v3.0 (commercial use allowed, source named). A complaint is not a finding: the record says which statements exist (initial assessment, final statement, follow-up) and quotes nothing.
Complaints where the office does not name the company are counted and left out. The subject (human rights, bribery...) is read from the page's own words. Prints counts only.   Usage: build_ukncp.py [test] [folder to keep the pages]"""
import collections, html, json, os, re, sys, time
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign
st = collections.Counter(); A = "https://www.gov.uk/api/content"; D = next((a for a in ARGS if os.path.isdir(a)), None)
def page(p):
    f = f"{D}/{re.sub(r'[^a-z0-9]+', '-', p.lower())[-120:]}.json" if D else None
    if f and os.path.exists(f): return json.load(open(f))
    b = curl(A + p, 60); time.sleep(.3); f and open(f, "wb").write(b); return json.loads(b)
C = page("/government/collections/uk-national-contact-point-statements"); L = C["links"].get("documents") or []; T = lambda s: clean(html.unescape(re.sub(r"<[^>]+>", " ", s or "")))
ANON = re.compile(r"(?i)^(?:an? |\d+ |the )?(?:uk|us)?[- ]*(?:based |registered )*(?:(?:uk|multinational|pharmaceutical|energy|insurance|registered|based|rating|indexing|organisation|and) )*(?:company|bank|multinational|companies|enterprise|firm)\b|^(?:uk )?bank [a-z]$|^(?:a|two|three|\d+) |company in the|rating and indexing|international company")
SUBJ = [("human rights", r"human rights"), ("bribery", r"\bbrib|corrupt"), ("labour", r"\blabou?r\b|trade union|workers|employment|collective bargaining"), ("environment", r"environment|climate|emission|pollut"), ("conflict areas", r"conflict|occupied|settlement|palestin|israel|\bwar\b|armed"), ("indigenous peoples and land", r"indigenous|land rights|resettle|evict"), ("consumers and disclosure", r"disclosure|misleading|consumer|greenwash|advertis"), ("surveillance", r"surveillance|spyware|interception")]
def about(t):
    m = re.search(r"(?i)complaints? (?:to|made to|by .{3,60}? to) (?:the )?(?:UK NCP|ORBC|UK National Contact Point).{0,12}?(?:about|against|concerning|regarding)\s+(?:the )?(.+)$", t) or re.search(r"(?i)complaint (?:about|against|concerning)\s+(.+)$", t) or re.search(r"(?i)\babout\s+(.+)$", t)
    return clean(m[1]) if m else None
W = writer("ukncp-v1"); done = {}
for x in L:
    t = clean(x["title"]); n = about(t); st["statements pages"] += 1
    if not n: st["not a case page"] += 1; continue
    p = page(x["base_path"]); body = T(p["details"].get("body")) + " " + T(p.get("description")); att = [clean(a.get("title")) for a in p["details"].get("attachments") or []]; day = (p.get("first_published_at") or "")[:10]; txt = " ".join([t, body] + att)
    n = re.sub(r"(?i)\s+(?:relating to|co-operation with|over |in relation to|global network|and their).*$", "", n); n = re.sub(r"\s*\((?:HPG|VOG|BTC|PwC|NCP)\)", "", n); parts = [n]
    if re.search(r"\band\b", n) and not re.search(r"(?i)oil (?:&|and) gas|rolls|marks and", n): parts = re.split(r"\s*,\s*|\s+and\s+", n)
    parts = [clean(re.sub(r"(?i)^(?:the )", "", q)).strip(" .,;") for q in parts if q]
    full = {w: m[0] for w in parts for m in [re.search(rf"\b{re.escape(w)}(?: [A-Z][\w&.-]+){{0,3}} (?:plc|PLC|Plc|Limited|Ltd|LLP|S\.A\.S?\.?|Inc|N\.V\.)\b", txt)] if m}
    kind = [k for k, rx in (("final statement", r"final statement"), ("follow-up", r"follow[- ]up"), ("initial assessment", r"initial assessment")) if re.search(rx, txt, re.I)]; S = [k for k, rx in SUBJ if re.search(rx, txt, re.I)]
    for w in parts:
        if ANON.search(w) or re.match(r"(?i)company [a-z]$", w) or len(w) < 2 or not re.match(r"[A-Z0-9]", w): st["the company is not named"] += 1; continue
        nm = full.get(w, w); nm = re.sub(r"\s*\([^)]*\)$", "", nm) or nm; b = foreign.bid(None, None, nm)[0]; url = "https://www.gov.uk" + x["base_path"]; ev = {"src": "uk-ncp-statements", "url": url, "published": day, "seen": DAY}
        if b not in done: done[b] = nm; W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "identity": "unresolved", "ev": ev})
        link(W, {"from": b, "to": b, "type": "event", "event": "responsible_business_complaint", "from_date": day or None, "authority": "UK National Contact Point for the OECD Guidelines", "case": t, "stage": kind or None, "subjects": S or None, "statements": att[:5] or None, "status": "a complaint; the statement gives the finding", "basis": "source_states", "conf": .9, "method": "named_by_the_office", "ev": ev}); st["company and case records"] += 1; [st.update([f"on {q}"]) for q in S]
st["COMPANIES"] = len(done)
if TEST and os.environ.get("SHOW"): [print("  ", x) for x in sorted(done.values())]
if not TEST and len(done) < 25: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
