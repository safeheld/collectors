"""Swiss Official Gazette of Commerce: every entry of the commercial register since September 2018 (about 300,000 a year), from the gazette's own public service.
Kept from each entry: company number, name, seat, form, capital, the people and firms entered or leaving with role, signing power and shares, auditors, bankruptcy, liquidation,
removal, merger and earlier names. Never kept: where a person lives or comes from. One file a month under src/ch-gazette/. Prints counts only.
The State Secretariat for Economic Affairs (SECO) confirmed on 29 December 2026 that this public service is free for automated retrieval and may be reused commercially under
its terms: only notices we need, never two requests at once, at night. So: one request at a time, 20:00 to 06:00 Swiss time only, each day saved so that a month goes on the next night.
Usage: swiss_gazette.py YYYYMM [YYYYMM ...]"""
import calendar, collections, concurrent.futures as cf, datetime, gzip, html, json, os, re, sys, threading, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
API = "https://amtsblattportal.ch/api/v1/publications"; UA = {"User-Agent": "Buckingham-Intelligence/1.0 (hello@safeheld.com)"}; T0 = time.time()
def get(u):
    last = ""
    for a in range(7):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read().decode("utf-8", "replace")
        except Exception as e:
            if getattr(e, "code", 0) == 404: return ""
            last = str(getattr(e, "code", 0) or type(e).__name__)
            if last in ("401", "403"): raise SystemExit("the gazette refused us: " + last)   # a refusal is final
            time.sleep(min(60, 3 * 2 ** a))
    raise SystemExit("the gazette stopped answering: " + last)
def day_refs(d):
    out, p = [], 0
    while True:
        t = get(f"{API}/xml?" + urllib.parse.urlencode({"publicationStates": "PUBLISHED", "tenant": "shab", "rubrics": "HR", "pageRequest.page": p, "pageRequest.size": 2000, "publicationDate.start": d, "publicationDate.end": d}))
        R = re.findall(r'<publication ref="([^"]+)".*?<subRubric>(\w+)</subRubric>\s*<language>(\w+)', t, re.S); out += R; n = re.search(r"<total>(\d+)", t); p += 1
        if not R or len(out) >= int(n[1] if n else 0): return out
tag = lambda t, x: (lambda m: html.unescape(m[1]).strip() or None if m else None)(re.search(rf"<{x}>(.*?)</{x}>", t, re.S))
# where the list of people starts, and whether they come or go
IN = (r"Eingetragene Person(?:en)?(?: neu oder mutierend| geändert)?|Inscriptions? ou modifications? de personne(?:\(s\)|s)?|(?:Nouvelles? )?[Pp]ersonnes?(?:\(s\))? inscrites?(?:\(s\))?(?: modifiées?)?(?: ou modifi\w+)?|Nouvelles? personnes? inscrites?|Titulaires?|Persone? iscritt[ae]|Nuove persone iscritte o modifiche|Nuova persona iscritta")
OUT = r"Ausgeschiedene Personen und erloschene Unterschriften|Gelöschte Person(?:en)?|[Pp]ersonnes?(?:\(s\))?(?: et signatures?(?:\(s\))?)? radiées?(?:\(s\))?|Persone dimissionarie e firme cancellate|Persona cancellata"
# French entries often name the role first: "Associé-gérant avec signature individuelle: Dupont Jean, de Genève, à Lancy"
ROLE = r"(?:Nouvel(?:le)?s?|Nouveaux?) (?:organe de révision|gérante?s?|administrat\w+|directeurs?|associé\S*)|Administration|Administrat(?:eur|rice)s?(?: (?:unique|président|délégué)e?s?)?|Associée?s?(?:[- ](?:et )?gérante?s?)?|Gérante?s?|Direct(?:eur|rice)s?|Liquidat(?:eur|rice)s?|Organe de révision|Comité|Conseil(?: de fondation| d'administration)?"
LABEL = re.compile(rf"(?:(?P<i>{IN})|(?P<o>{OUT})|(?P<r>{ROLE})(?P<sg> avec signature [^:;.]{{4,40}})?)\s*:")
STOP = re.compile(r"(?<!\bSt)(?<!\bDr)(?<!\bSte)(?<!\bProf)(?<!\bInh)(?<!\bMme)(?<!\bJr)(?<!\b[A-Z])\.\s+(?=[A-ZÀ-Ý])|\.\s*$|\]\.\s")
TITLE = re.compile(r"\b(?:Dr|Prof|Dipl|lic|med|iur|Ing|jur|rer|pol|oec|phil|dent|vet|MBA|PhD)\b\.?(?:-Ing\.?)?\s*", re.I)
UID = re.compile(r"CHE-\d{3}\.\d{3}\.\d{3}"); SHARES = re.compile(r"(?:(?:mit|avec|con|with|pour|titulaire de|détient(?: désormais)?)\s+)?\b([\d'’]+)\s+(?:Stammanteil\w*|Anteil\w*|parts?(?: sociales?)?|quot[ae]\w*|shares?)\s+(?:zu je|de|da|à|di)\s+CHF\s+([\d'’.]+)", re.I)
SIGN = re.compile(r"(?:mit|avec|con)\s+(Einzelunterschrift|Einzelprokura|Kollektivunterschrift[^,;\[]*|Kollektivprokura[^,;\[]*|signature individuelle|signature collective[^,;\[]*|firma individuale|firma collettiva[^,;\[]*)|(ohne Zeichnungsberechtigung|sans droit de signature|senza diritto di firma)", re.I)
PLACE = re.compile(r"^(?:von|in|aus|de|d'|du|des|à|au|aux|en|da|di|a|ad)\b|^d['’]|Staatsangehörig|ressortissant|cittadin|originaire|^et\b|^und\b|^e\b|^(?:c/o)\b", re.I)
num = lambda x: float(re.sub(r"['’\s]", "", x)) if x and re.sub(r"['’\s.]", "", x).isdigit() else None
def person(x):   # "Birkel, Thomas, von Arni (AG), in Arni (AG), Gesellschafter und Geschäftsführer, mit Einzelunterschrift, mit 102 Stammanteilen zu je CHF 100.00 [bisher: ...]"
    before = bool(re.search(r"\[\s*(?:wie )?(?:bisher|précédemment|jusqu|jusque|come finora|finora)|jusqu'ici|continue", x, re.I)); x = re.sub(r"\s*\[[^\]]*\]?", "", x).strip(" .;"); u = UID.search(x)
    if len(x) < 5: return None
    P = [p.strip() for p in x.split(",") if p.strip()]; s = SHARES.search(x); sg = SIGN.search(x); rest = []
    for p in P[1:]:
        q = re.sub(r"\s*\(.*?\)", "", p).strip()
        if PLACE.search(q) or SHARES.search(p) or re.match(r"(?:mit|avec|con|ohne|sans|senza)\b", q, re.I) or not q: continue
        rest.append(q)
    rest = [q for q in rest if not re.match(r"citoyen|ressortissant|pour \d|(?:maintenant )?domicilié|signature |lesquels|laquelle|lequel|genannt |dit |dite |detto |detta |né |née |nata |nato ", q)]
    if u: nm, role = re.sub(r"\s*\(?\s*CHE-[\d.]+\s*\)?", "", P[0]).strip(), rest
    else: nm, role = (P[0], rest) if not rest or rest[0][:1].islower() or len(P) < 2 else (f"{rest[0]} {P[0]}", rest[1:])   # surname first, then given names
    nm = re.sub(r"\s+", " ", TITLE.sub("", nm)).strip() if not u else nm
    if not nm or len(nm) > 120 or not re.search(r"[A-Za-zÀ-ÿ]{2}", nm): return None
    o = {"n": nm, "r": ", ".join(role)[:120] or None, **({"b": 1} if before else {})}   # b: was there before this entry, so the entry's date is not the day they started
    if u: o["u"] = u[0]
    if sg: o["s"] = (sg[1] or sg[2]).strip()[:60]
    if s: o["q"], o["v"] = num(s[1]), num(s[2])
    return o
def people(t):
    I, O = [], []; cut = list(LABEL.finditer(t))
    for k, m in enumerate(cut):
        b = t[m.end(): cut[k + 1].start() if k + 1 < len(cut) else len(t)]; e = STOP.search(b); b = b[:e.start()] if e else b; L = O if m["o"] else I
        for x in re.split(r";|,? et (?=[A-ZÀ-Ý][\w'-]+ [A-ZÀ-Ý])" if m["r"] else r";", b):
            p = person(x)
            if not p or len(p["n"].split()) > 9: continue
            if m["r"]:
                if re.match(r"(?:par|selon|le|la|les|un|une|CHF|\d)\b", p["n"], re.I): continue
                p["r"] = p.get("r") or re.sub(r"^(?:Nouvel(?:le)?s?|Nouveaux?) ", "", m["r"]); 
                if m["sg"] and "s" not in p: p["s"] = m["sg"].replace("avec", "").strip()
            L.append(p)
    return I, O
def running(T):   # "Favre Heinz n'est plus gérant", "Signature collective à deux est conférée à Siri Caroline, de Monaco, à Nyon, directrice", "Lang Mathias, de X, à Y, est membre du conseil"
    I, O = [], []; ok = lambda n: re.fullmatch(r"[A-ZÀ-Ý][\w'’.-]+(?: (?:de|da|von|van|di|del|la|le|dos|[A-ZÀ-Ý][\w'’.-]*)){1,7}", n or "")
    for z in re.split(r"\s*[|]\s*", T):
        m = re.match(r"([A-ZÀ-Ý].{3,140}?)(?: \(CHE-[\d.]+\))?,? (?:qui )?n(?:'est|e sont|’est) plus ([^;,.]{4,60})", z)
        if m: O += [{"n": x, "r": m[2]} for x in re.split(r", | et ", m[1]) if ok(x)]
        m = re.search(r"(?:[Ss]ignature|[Pp]rocuration)( [^,;]{4,40}?)? (?:est |a été )?conférée à ([A-ZÀ-Ý].+)", z)
        if m:
            for x in re.split(r";|,? et (?=[A-ZÀ-Ý][\w'-]+ [A-ZÀ-Ý])", m[2]):
                p = person(x)
                if p and ok(p["n"]): p.setdefault("s", ("signature" + (m[1] or "")).strip()); I.append(p)
        m = re.match(r"([A-ZÀ-Ý][^,;]{4,70}), (?:de|d'|du|des)\b[^,;]*, (?:à|au|aux)\b [^,;]*, (?:est|a été) (?:maintenant |désormais )?(?:nommée? |élue? )?([^.;,]{5,90}?)(?: avec (signature [^.;,]{4,40}))?(?:[.;,]|$)", z)
        if m and ok(m[1]): I.append({"n": m[1], "r": m[2], **({"s": m[3]} if m[3] else {})})
    return I, O
EVENTS = [("bankruptcy_opened", r"Konkurs eröffnet|faillite prononcée|prononcé la faillite|fallimento (?:è stato )?(?:dichiarato|pronunciato)|decretato il fallimento|dissoute par suite de faillite"), ("bankruptcy_lifted", r"Konkurs\w* (?:widerrufen|aufgehoben)|annulé le jugement déclaratif de faillite|faillite (?:est |a été )?révoquée|revocato il fallimento"),
          ("bankruptcy_closed", r"Konkursverfahren (?:wurde |ist )?(?:mangels Aktiven )?(?:eingestellt|geschlossen|abgeschlossen)|procédure de faillite[^.]*(?:clôturée|suspendue)|procedura di fallimento[^.]*(?:chiusa|sospesa)"), ("liquidation", r"(?:Gesellschaft|société|società)[^.]{0,80}(?:aufgelöst|est dissoute|è sciolta)|in Liquidation\b|en liquidation\b|in liquidazione\b"),
          ("debt_moratorium", r"Nachlassstundung|sursis concordataire|moratoria concordataria"), ("merger", r"\bFusion\b|\bfusion\b|fusione")]
def read(r):
    t = get(r[0]); x = tag(t, "publicationText")
    if not x: return None
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)); new = tag(t, "commonsNew") or tag(t, "commonsActual") or ""; I, O = people(x); body = x.split("). ", 1)[-1]
    o = {"i": r[0].split("/")[-2], "d": tag(t, "publicationDate"), "k": {"HR01": "new", "HR02": "change", "HR03": "removed"}.get(r[1], r[1]), "u": tag(new, "uid") or (lambda m: m and m[0])(UID.search(x)), "n": tag(new, "name"), "seat": tag(new, "seat"), "form": tag(new, "legalForm"), "cap": num(tag(new, "nominal"))}
    old = tag(tag(t, "commonsActual") or "", "name") if "<commonsNew>" in t else None
    if old and old != o["n"]: o["was"] = old
    e = [k for k, rx in EVENTS if re.search(rx, body)]
    if e: o["e"] = e
    if "merger" in e: o["m"] = [u for u in dict.fromkeys(UID.findall(body)) if u != o["u"]][:4]
    if I: o["in"] = I[:60]
    if O: o["out"] = O[:60]
    if not I and not O or r[2] == "fr":   # roles written in running text: only the sentences that name a role are kept, and read again in the build
        T = [z for z in re.split(STOP, body) if z and len(z) < 400 and re.search(r"signature|administrat|gérant|associé|directeur|directrice|président|liquidat|organe de révision|fondé de|procuration", z, re.I) and not LABEL.search(z + ":" if False else z) and not re.search(r"^(?:But|Nouveau but|Statuts|Capital|Communication)", z)]
        T = " | ".join(z for z in T if not re.search(r"raison (?:sociale|de commerce)", z)); a, b = running(T)
        if a: o["in"] = o.get("in", []) + [p for p in a if p["n"] not in {q["n"] for q in o.get("in", ())}]
        if b: o["out"] = o.get("out", []) + b
        if T and not a and not b: o["t"] = T[:600]
    return {k: v for k, v in o.items() if v not in (None, "")}
def night():   # 20:00 to 06:00 in Switzerland
    from zoneinfo import ZoneInfo
    h = datetime.datetime.now(ZoneInfo("Europe/Zurich")).hour; return h >= 20 or h < 6
def month(ym):
    y, m = int(ym[:4]), int(ym[4:]); days = [datetime.date(y, m, d) for d in range(1, calendar.monthrange(y, m)[1] + 1)]; parts, st = [], collections.Counter()
    for d in days:
        if d.weekday() > 4 or d >= datetime.date.today(): continue
        k = f"src/ch-gazette-days/{ym}/{d.isoformat()}.jl.gz"; have = store.get(k)
        if have is None:
            out = []
            for r in day_refs(d.isoformat()):
                if not night() or time.time() - T0 > 5.4 * 3600: print("ch gazette", ym, "stopped at", d, "goes on another night", dict(st), flush=True); return False
                o = read(r); time.sleep(0.05)
                if o: out.append(o)
                else: st["empty"] += 1
            have = gzip.compress("\n".join(json.dumps(o, ensure_ascii=False) for o in out).encode(), 6); store.put(k, have); st["days read"] += 1
        L = [x for x in gzip.decompress(have).decode().split("\n") if x]; parts += L; st["entries"] += len(L)
        if os.environ.get("ONE_DAY"): print("one day", dict(st), round(time.time() - T0), "s", flush=True); return False
    store.put(f"src/ch-gazette/{ym}.jl.gz", gzip.compress("\n".join(parts).encode(), 6)); print("ch gazette", ym, len(parts), dict(st), round(time.time() - T0), "s", flush=True); return True
if __name__ == "__main__":
    if not night(): raise SystemExit("day time in Switzerland: read at night only")
    for ym in sys.argv[1:]:
        if not month(ym): break
