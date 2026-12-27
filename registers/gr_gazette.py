"""Greece, Government Gazette, issue for joint-stock companies, limited companies and the commercial register (ΦΕΚ ΤΑΕ-ΕΠΕ και ΓΕΜΗ), National Printing House, whole issues, free, no account: https://search.et.gr
The issue closed at the end of 2017, when notices moved to the register's own site; every record therefore carries the day of its notice: it says who ran the company THEN.
Kept: company name, register number (ΑΡ.Μ.Α.Ε.), Γ.Ε.ΜΗ. number where printed, seat, day, members of the board with their post, managers of limited companies. NEVER kept: identity card, passport and tax numbers, birth, parents, home address.
Saves src/gr-gazette/YEAR-FIRST.jl.gz (blocks of 1,000 issues). Needs pdftotext. Prints counts only.   Usage: gr_gazette.py YEAR [YEAR ...] | gr_gazette.py test YEAR FIRST LAST   [out=FOLDER]"""
import collections, gzip, json, os, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
B = "https://ia37rg02wpsa01.blob.core.windows.net/fek/11/"; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; T0 = time.time(); st = collections.Counter()
LAST = {1998: 10078, 1999: 10626, 2000: 11915, 2001: 11556, 2002: 13025, 2003: 14102, 2004: 15289, 2005: 13310, 2006: 14054, 2007: 14610, 2008: 14284, 2009: 15003, 2010: 15225, 2011: 13883, 2012: 14969, 2013: 13500, 2014: 13658, 2015: 9000, 2016: 6000, 2017: 4500}   # last issue seen in each year, some rounded up; a number that does not exist is passed over
def text(y, n):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "a.pdf")
        for t in range(4):
            r = subprocess.run(["curl", "-sS", "-m", "120", "-A", UA, "-o", f, "-w", "%{http_code}", f"{B}{y}/{y}11{n:05d}.pdf"], capture_output=True, text=True)
            if r.stdout == "404": return None
            if r.stdout == "200": break
            time.sleep(3 * (t + 1))
        else: st["no answer"] += 1; return None
        t = subprocess.run(["pdftotext", f, "-"], capture_output=True).stdout.decode("utf-8", "replace")
    if len(re.findall("[À-ÿ]", t)) > 3 * len(re.findall("[Α-Ωα-ω]", t)): t = t.encode("cp1252", "replace").decode("cp1253", "replace")   # issues before 2006 were set with an old character table
    return t
U, L = "Α-ΩΆΈΉΊΌΎΏΪΫ", "α-ωάέήίόύώϊϋΐΰς"; W1 = rf"(?:[{U}][{L}]+|[{U}]{{2,}}|[{U}][{L}]{{0,3}}\.|[A-Z][A-Za-z.’'\-]+|(?:[Α-Ω]\.))"; NAME = re.compile(rf"({W1}(?:[ −\-]+(?:{W1}|de|van|von|der|di|del|la|al|bin)){{1,4}})")
ROLE = re.compile(r"Αντιπρ[οό]εδρ\w*|Πρ[οό]εδρ\w*|ΑΝΤΙΠΡΟΕΔΡΟΣ|ΠΡΟΕΔΡΟΣ|Διευθ[υύ]ν\w+ ?(?:και Εντεταλμ[εέ]ν\w+ )?Σ[υύ]μβο[υύ]λ\w*|ΔΙΕΥΘΥΝΩΝ ΣΥΜΒΟΥΛΟΣ|Εντεταλμ[εέ]ν\w+ Σ[υύ]μβο[υύ]λ\w*|Μ[εέ]λο[ςυ]\w*|ΜΕΛΟΣ|Σ[υύ]μβουλος|ΣΥΜΒΟΥΛΟΣ|Γραμματ[εέ]α\w*|Ταμ[ιί]α\w*"); ITEM = re.compile(r"(?:(?<=\s)|^)(?:\d{1,2} ?[.)]|[α-ιΑ-Ι]\))\.? ?(?=[Α-ΩΆ-ΏA-Z])")
NOT = re.compile(r"(?i)συμβο[υύ]λ|εταιρ|πρακτικ|μητρ[ωώ]|διοικητικ|πρ[οό]εδρ|δι[εέ]υθ|διευθ|μ[εέ]λο[ςσ]|γενικ|συν[εέ]λευσ|αριθμ|υπηρεσ|κεφ[αά]λα|καταστατ|ελλην|αττικ|αθην|δ[ηή]μο|νομ[οό]|[αά]ρθρ|οδ[οό]ς|σκοπ|[εέ]δρα|δι[αά]ρκε|ανων|αντιπρ|ταμ[ιί]α|γραμματ|εκπροσ|μετ[οό]χ|ισολογ|απ[οό]φασ|limited|company|holding|εντεταλμ|υπογραφ|κ[αά]τοικ|ιδι[οό]τ|εκτελεστ")
def names(x):   # one numbered line -> (name, post)
    r = ROLE.search(x[:700])
    if not r: return None
    q = ROLE.match(x, re.match(r"(?:\s*του (?:Δ\.Σ\.|Διοικητικού Συμβουλίου))?\s*(?:και|,|−|-|&|–|/)?\s*(?:ο |η )?", x[r.end():]).end() + r.end()); post = f"{r[0]} / {q[0]}" if q else r[0]; y = re.sub(r"^(?:[οηΟΗ]\s+|κ\.\s*|κα\s+|τον\s+|την\s+)", "", x.strip()); m = ROLE.match(y) or re.match(r"(?:[Ωω]ς )?(?:[^:]{3,70}):\s", y)
    if m: k = y.find(":"); y = y[k + 1:].strip() if 0 < k < 90 else re.split(r"\b(?:ο|η|τον|την|κ\.|είναι ο|Δ\.Σ\.)\s", y[m.end():], maxsplit=1)[-1].strip(" ,.−-:"); y = re.sub(r"^(?:[οη]\s+|κ\.\s*|κα\s+)", "", y)
    m = NAME.match(y)
    if not m: return None
    n = re.split(r" (?:του|της|ΤΟΥ|ΤΗΣ) ", m[1])[0].strip(" .−-"); n = re.sub(r"\s+", " ", n)
    return (n, post) if 6 < len(n) < 60 and not NOT.search(n) and " " in n else None
def notice(x, y, issue):
    s = re.sub(r"\s+", " ", re.sub(r"([Α-ωΆ-ώ])[−-]\s*\n\s*([Α-ωΆ-ώ])", r"\1\2", x)); m = re.search(r"επων[υύ]μ[ιί]α\s*(?:της\s*)?[:«\"“]+\s*(.{3,220}?)\s*[»\"”]", s)
    if not m: return None
    o = {"n": m[1].strip(" «\""), "y": f"{y}/{issue}"}; k = re.search(r"(?:Μητρ[ωώ]ου|Μ\.?Α\.?Ε\.?|ΑΡΜΑΕ)\s*(?:Α\.?Ε\.?)?\s*:?\s*(\d{2,6}\s?/\s?\d{0,3}[Α-ΩA-Z]{0,3}\s?/\s?[ΒB]\s?/\s?\d\d\s?/\s?[\dΑ-Ω()]{1,8})", s); g = re.search(r"Γ\.?\s?Ε\.?\s?Μ\.?\s?Η\.?[^\d]{0,14}(\d{9,12})\b", s); d = re.search(r"Την (\d{1,2})[.−\-/ ](\d{1,2})[.−\-/ ](\d{4})", s); e = re.search(r"εδρε[υύ]ει (?:στ\w+ |εις )?(?:Δ[ηή]μο |Κοιν[οό]τητα )?([Α-ΩΆ-Ώ][α-ωά-ώ]+(?: [Α-ΩΆ-Ώ][α-ωά-ώ]+)?)", s)
    if k: o["id"] = k[1].replace(" ", "").replace("B", "Β")
    if g: o["g"] = g[1]
    if d and 0 < int(d[2]) < 13: o["d"] = f"{d[3]}-{int(d[2]):02d}-{int(d[1]):02d}"
    if e: o["t"] = e[1]
    i = re.search(r"Διοικητικ|ΔΙΟΙΚΗΤΙΚ|Δ\.Σ\.", s); P = []
    if i:
        z = s[i.start():i.start() + 14000]; C = [q.end() for q in ITEM.finditer(z)]
        for a, b in zip(C, C[1:] + [len(z)]):
            q = names(z[a:min(b, a + 700)])
            if q and q[0] not in [p[0] for p in P]: P.append(q)
        if len(P) < 2: P = []
    if not P:   # limited company: "Διαχειριστής ορίζεται ο Χ Υ του Ζ"
        for q in re.finditer(r"[Δδ]ιαχειρ[ιί]στ\w+[^.;:«]{0,90}?\b(?:ορ[ιί]\w+|διορ[ιί]\w+|εξελ[εέ]γ\w+|ο εταίρος|η εταίρος)\s*(?:οι εταίροι |ο εταίρος |η εταίρος |κοινώς |απ[οό] κοινού )?(?:ο |η |οι |τον |την |κ\.\s*)*", s):
            m = NAME.match(s[q.end():]); n = re.split(r" (?:του|της) ", m[1])[0].strip(" .") if m else ""
            if 6 < len(n) < 60 and " " in n and not NOT.search(n): P.append((n, "Διαχειριστής"))
    if not P: return None
    o["p"] = [list(p) for p in P[:15]]; st["people"] += len(o["p"]); return o
def issue(j):
    y, n = j; t = text(y, n)
    if not t: st["numbers without an issue"] += 1; return []
    st["issues"] += 1; X = re.split(r"\n\(\d{1,3}\)\s*\n", t)[1:]; st["notices"] += len(X); out = [o for o in (notice(x, y, n) for x in X) if o]; st["notices that name who runs the company"] += len(out); return out
if __name__ == "__main__":
    OUT = next((a[4:] for a in sys.argv if a.startswith("out=")), None); A = [a for a in sys.argv[1:] if not a.startswith("out=")]; R = int(os.environ.get("READERS", "8")); END = T0 + 335 * 60
    if A[0] == "test": J = [(int(A[1]), int(A[2]), int(A[3]))]
    else: J = [(int(y), a, min(a + 999, LAST[int(y)])) for y in A for a in range(1, LAST[int(y)] + 1, 1000)]; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
    for y, a, b in J:
        if time.time() > END: print("out of time before", y, a); break
        with ThreadPoolExecutor(R) as ex: L_ = [o for l in ex.map(issue, [(y, n) for n in range(a, b + 1)]) for o in l]
        x = "\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in L_); print("greek gazette", y, a, b, len(L_), dict(st), round(time.time() - T0), "s", flush=True)
        if OUT: open(os.path.join(OUT, f"{y}-{a:05d}.jl"), "w").write(x)
        elif A[0] != "test": store.put(f"src/gr-gazette/{y}-{a:05d}.jl.gz", gzip.compress(x.encode(), 6))
