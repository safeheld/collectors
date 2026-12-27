"""Liechtenstein, official gazette (eAmtsblatt): every entry of the commercial register since mid 2015: companies, establishments, foundations and trust enterprises, who came and who left: https://apps.llv.li/amtsblatt/
One public page a notice, numbered; read gently, a few at a time. Kept: number, name, seat, form, day, people and firms with their role. Never kept: where a person lives or comes from.
Saves src/li-gazette/BLOCK.jl.gz, blocks of 5,000 numbers (block 7 = 35,000 to 39,999). Prints counts only.   Usage: li_gazette.py FIRST_BLOCK LAST_BLOCK  |  li_gazette.py test NUMBER [NUMBER ...]  |  li_gazette.py now (the last two blocks)   [out=FOLDER]"""
import collections, gzip, html, json, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
U = "https://apps.llv.li/amtsblatt/kundmachung/"; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; OUT = next((a[4:] for a in sys.argv if a.startswith("out=")), None); A = [a for a in sys.argv[1:] if not a.startswith("out=")]; T0 = time.time(); st = collections.Counter()
if not OUT and A[0] != "test": sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
MON = {m: i + 1 for i, m in enumerate("Jan Feb März Apr Mai Juni Juli Aug Sep Okt Nov Dez".split())}
def get(u):
    for t in range(5):
        r = subprocess.run(["curl", "-sSL", "--compressed", "-m", "60", "-A", UA, u], capture_output=True)
        if r.returncode == 0 and len(r.stdout) > 5000: return r.stdout.decode("utf-8", "replace")
        time.sleep(3 * (t + 1))
    st["no answer"] += 1; return ""
def txt(t): return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|select).*?</\1>", " ", t))).split())
HEAD = re.compile(r"(\d\d?)\. (\w+)\.? (\d{4}) \| (\d+/\d{4}) \| Handelsregister Eintragungen (.*?)(?: Amt für Justiz (?:Giessenstrasse|Äulestrasse|\S+strasse)| Drucken Liechtensteinische|$)", re.S)
CO = re.compile(r"^(.*?), in ([^,]{3,40}), (FL-\d{4}\.\d{3}\.\d{3}-\d)(.*)$", re.S); LAB = re.compile(r"(Erloschene Angaben zur Verwaltung|Angaben zur Verwaltung(?: neu oder mutierend| neu)?)\s*:")
FORM = re.compile(r"\b(Aktiengesellschaft|Gesellschaft mit beschränkter Haftung|(?:Eingetragene )?Stiftung|Anstalt|Treuunternehmen|Verein|Genossenschaft|Zweigniederlassung[^.(]*|Kollektivgesellschaft|Kommanditgesellschaft|Einzelfirma|Einzelunternehm\w*|Trust|Treuhänderschaft\w*|Europäische Gesellschaft[^.(]*|Investmentunternehmen|Kommanditaktiengesellschaft|Selbständiges Vermögen|Stille Gesellschaft|Hinterlegte Stiftung|Protected Cell Company|Europäische\w* [^.(]*)\b")
ORG = re.compile(r"\b(AG|Anstalt|Aktiengesellschaft|reg\.?|GmbH|Trust|Treu\w*|Establishment|Etablissement|S\.?A\.?|Ltd\.?|Limited|Inc\.?|LLC|Stiftung|Foundation|Services?|Revision\w*|KG|Partners?|Holding|S\.?à?r\.?l\.?|Corp\w*|Company|Bank|Advisory|Consult\w*|Fiduciaria|Société|Est\.|Gesellschaft|Verein|Gemeinde|Land Liechtenstein|Limitada|S\.p\.A\.?|B\.V\.?|N\.V\.?|Audit|Management|Group)(?=\W|$)", re.I)
TITLE = re.compile(r"\b(?:Dr|Prof|Dipl|lic|med|iur|Ing|jur|rer|pol|oec|phil|Mag|MMag|DDr|LL\.M|MBA|BSc|MSc|HSG|FH|Betr|Kfm|Kffr|techn|publ|h\.c|em|nat|theol|dent|vet|arch|ETH|Oec)\b\.?\s*", re.I)
def person(x):
    before = "[bisher" in x; x = re.sub(r"\s*\[[^\]]*\]?", "", x).strip(" .;,"); P = [p.strip() for p in x.split(",") if p.strip()]
    if not P: return None
    i = next((k for k, p in enumerate(P) if p.startswith("StA:") or re.match(r"(?:[A-Z]{1,3}-)?-?\d{1,6}(?:-\d+)? \S", p)), None); roles = [p for p in P[(i or 1):] if not re.match(r"StA:|(?:[A-Z]{1,3}-)?-?\d|mit |ohne |in |von ", p) and re.match(r"[A-ZÄÖÜ]", p)]; person_ = any(p.startswith("StA:") for p in P)
    if person_ or (len(P) > 1 and i != 1 and not ORG.search(P[0]) and not re.match(r"Mitglied|Präsident|Liquidator|Revision|Repräsent|Geschäftsf|Verwahr", P[1])): nm = " ".join((TITLE.sub("", P[1]) + " " + TITLE.sub("", P[0])).split()); roles = [r for r in roles if r != P[1]]; k = "p"
    else: nm = P[0]; k = "c" if ORG.search(nm) or not person_ else "p"
    nm = re.sub(r"\s+\.\s*", " ", nm).strip(" .")
    if len(nm) < 3 or len(nm) > 140: return None
    s = next((p[4:] for p in P if p.startswith("mit ") and "unterschrift" in p.lower()), None)
    return {"n": nm, "k": k, "r": ", ".join(roles)[:140] or None, **({"b": 1} if before else {}), **({"s": s} if s else {})}
def one(i):
    t = txt(get(f"{U}display/{i}")); m = HEAD.search(t)
    if not m: st["other notices or none"] += 1; return None
    d, mo, y, nr, b = m.groups(); c = CO.match(b); st["register entries"] += 1
    if not c: st["entries without a register number"] += 1; return None
    o = {"i": i, "d": f"{y}-{MON.get(mo[:4] if mo.startswith('März') else mo, MON.get(mo[:3], 1)):02d}-{int(d):02d}", "id": c[3], "n": c[1].strip(), "t": c[2].strip()}; r = c[4]; f = FORM.search(r[:700]); o["f"] = f[1].strip() if f else None
    if "(Neueintragung)" in r[:900]: o["new"] = 1
    q = re.search(r"(?:Firma bzw\. Name|Name|Firma) neu: (.+?)\.(?: [A-ZÄÖÜ]|$)", r); o["n2"] = q[1].strip() if q else None
    if re.search(r"(?:wird|wurde|ist) .{0,120}(?:gelöscht)|Löschung (?:der|des|infolge)|von Amtes wegen gelöscht", r): o["gone"] = 1
    if re.search(r"Konkurs(?:es)? eröffnet|Konkurseröffnung", r): o["bankr"] = 1
    L = list(LAB.finditer(r))
    for k, a in enumerate(L):
        x = r[a.end(): L[k + 1].start() if k + 1 < len(L) else len(r)]
        P = [person(z) for z in re.split(r";", x)]; P = [p for p in P if p]
        o.setdefault("out" if a[1].startswith("Erl") else "in", []).extend(P); st["left" if a[1].startswith("Erl") else "came or changed"] += len(P)
    return {k: v for k, v in o.items() if v}
if __name__ == "__main__":
    if A[0] == "test": J = {"test": [int(x) for x in A[1:]]}
    elif A[0] == "now": top = max(int(x) for x in re.findall(r"kundmachung/display/(\d+)", get(U + "rubrik/HREIN"))); J = {b: range(b * 5000, min(top + 1, b * 5000 + 5000)) for b in (top // 5000 - 1, top // 5000)}
    else: J = {b: range(b * 5000, b * 5000 + 5000) for b in range(int(A[0]), int(A[1]) + 1)}
    for b, I in J.items():
        with ThreadPoolExecutor(int(os.environ.get("READERS", "6"))) as ex: L = [x for x in ex.map(one, I) if x]
        print("liechtenstein gazette", b, len(L), dict(st), round(time.time() - T0), "s", flush=True); x = "\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in L)
        if OUT: open(os.path.join(OUT, f"{b}.jl"), "w").write(x)
        elif b != "test": store.put(f"src/li-gazette/{int(b):03d}.jl.gz", gzip.compress(x.encode(), 6))
