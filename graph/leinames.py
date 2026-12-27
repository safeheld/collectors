"""The names of companies that hold an LEI, to join a name in another public record to one company. Read from the Global LEI Foundation's golden copy (CC0 1.0, new three times a day), streamed and never kept.
Only active legal entities count, never branches or funds; a name that two active companies of one country share joins to none of them. Usage: N = leinames.load(pairs) with pairs = (country, name) to be looked up; N.find(country, name) gives
(lei, how, how sure), None or False as legalname.Names does; N.info[lei] = (name, country, city, number in the home register). LEI_TSV=<file> reads a slim copy instead (tests)."""
import csv, gzip, io, os, re, struct, subprocess, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from legalname import Names, legal, stems, wanted
URL = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes/lei2/latest.csv"; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
COL = ["LEI", "Entity.LegalName", "Entity.LegalAddress.Country", "Entity.LegalAddress.City", "Entity.RegistrationAuthority.RegistrationAuthorityEntityID", "Entity.EntityStatus", "Entity.EntityCategory"]
class Unzip(io.RawIOBase):   # the one file inside a zip, read as it arrives
    def __init__(s, f):
        s.f = f; h = f.read(30)
        if h[:4] != b"PK\x03\x04": raise SystemExit("the LEI file did not arrive: nothing written")
        a, b = struct.unpack("<HH", h[26:30]); f.read(a + b); s.d = zlib.decompressobj(-15); s.b = b""
    def readable(s): return True
    def readinto(s, b):
        while not s.b:
            c = b"" if s.d.eof else s.f.read(1 << 18)
            if not c: return 0
            s.b = s.d.decompress(c)
        n = min(len(b), len(s.b)); b[:n] = s.b[:n]; s.b = s.b[n:]; return n
def rows():   # lei, legal name, country, city, home register number, status, category, other names
    t = os.environ.get("LEI_TSV")
    if t:
        for l in gzip.open(t, "rt", encoding="utf-8"):
            r = l.rstrip("\n").split("\t"); yield (*r[:7], [x for x in r[7].split("|") if x])
        return
    p = subprocess.Popen(["curl", "-sSL", "--fail", "-m", "3600", "-A", UA, URL], stdout=subprocess.PIPE, bufsize=1 << 20)
    R = csv.reader(io.TextIOWrapper(io.BufferedReader(Unzip(p.stdout), 1 << 20), "utf-8-sig", newline="")); H = next(R); ix = {c: i for i, c in enumerate(H)}
    O = [i for i, c in enumerate(H) if c in ("Entity.OtherEntityNames.OtherEntityName.1", "Entity.OtherEntityNames.OtherEntityName.2", "Entity.TransliteratedOtherEntityNames.TransliteratedOtherEntityName.1")]; n = 0
    for r in R: n += 1; yield (*(r[ix[c]] for c in COL), [r[i] for i in O if r[i]])
    if p.wait() or n < 2_500_000: raise SystemExit(f"the LEI file is not whole ({n} rows): nothing written")
GULF = re.compile(r"\s*[-,(]*\s*(?<![\w])(?:Q\.? ?[PC]\.? ?S\.? ?C\.?(?: ?\(?C\)?)?|Q\.? ?S\.? ?C\.?|P\.? ?J\.? ?S\.? ?C\.?|P\.? ?S\.? ?C\.?|K\.? ?S\.? ?C\.? ?P?\.?|B\.? ?S\.? ?C\.?(?: ?\(?c\)?)?|S\.? ?A\.? ?O\.? ?G\.?|S\.? ?A\.? ?L\.?|S\.? ?A\.? ?E\.?|J\.? ?S\.? ?C\.?|(?:SAUDI |PUBLIC |CLOSED )*JOINT STOCK COMPANY|PUBLIC SHAREHOLDING COMPANY|ANON[Iİ]M (?:[SŞ][Iİ]RKET[Iİ]|ORTAKLI[GĞ]I)|A\.? ?[SŞ]\.?|T\.? ?A\.? ?[SŞ]\.?|A\.? ?O\.?)\)?[\s.)]*$", re.I)
FORMS = {"QA", "AE", "KW", "BH", "OM", "SA", "LB", "EG", "JO", "TR"}   # countries whose legal forms the house key does not know: taken off on both sides, so the name alone must belong to one company
def bare(c, n): return GULF.sub("", n or "") or n if c in FORMS else n
SHORT = re.compile(r"\W*\w{1,3}(?!\w)")
def tiny(c, n):   # Eni, UCB, SAP, BMW: the house key leaves out names of fewer than four letters. Here they count where the legal form is written and is the same on both sides
    k, f = legal(c, n) if c else (None, None); return (c, k, f) if k and f and 2 <= len(k) < 4 else None
class Found(Names):   # legal names first; other names (former, translated, trading) only where no legal name fits
    def __init__(self): super().__init__(); self.info, self.tiny, self.other = {}, {}, Names()
    def find(self, c, n):
        t = tiny(c, n)
        if t:
            if t not in self.tiny: return None
            return (self.tiny[t], "short name and legal form", .8) if self.tiny[t] else False
        n = bare(c, n); r = super().find(c, n)
        if not r and (o := self.other.find(c, n)):
            v = {x for k, *_ in wanted(c, n) for x in self.d.get(k, {}).values()}
            if not v or v == {o[0]}: return o[0], "other " + o[1], round(o[2] - .05, 2)
        return r
def load(pairs, others=True):
    want, lands, small = set(), set(), set()
    for c, n in pairs: lands.add(c); want.update(k for k, *_ in wanted(c, bare(c, n))); small.add(tiny(c, n))
    N = Found()
    for lei, name, c, city, num, status, cat, more in rows():
        if c not in lands or status != "ACTIVE" or cat in ("BRANCH", "FUND"): continue
        t = tiny(c, name) if SHORT.match(name) else None
        if t and t in small: N.tiny[t] = None if t in N.tiny and N.tiny[t] != lei else lei; N.info[lei] = (name, c, city, num)
        for x, D in [(name, N), *((m, N.other) for m in (more if others else ()))]:
            for k, f in stems(c, bare(c, x)):
                if k in want: D.load(k, f, lei); N.info[lei] = (name, c, city, num)
    return N
WORLD = ("BE", "NL", "LU", "FR", "DE", "GB", "US", "IT", "ES", "CH", "AT", "IE", "SE", "NO", "DK", "FI", "PT", "GR", "PL", "CZ", "JE", "GG", "KY", "BM", "VG", "CA", "JP", "SG", "HK", "AU", "QA", "AE", "SA", "KW", "CY", "MT", "ZA", "IN", "CN", "KR", "LI", "MC", "BG", "RO", "HU", "TR", "IL", "NZ", "MX", "BR")
G_C = lambda F: next(c for c, r in F if r)
def anywhere(N, name, home=None):   # a holder whose country the source does not give: joined where companies of one country only carry exactly that name (load it first with everywhere([...]))
    if home and (r := N.find(home, name)): return r[0], r[1], .8
    F = [(c, N.find(c, name)) for c in WORLD]; G = [r for _, r in F if r]
    return (G[0][0], "legal_name_unique_in_all_countries_looked_at", .7) if len(G) == 1 and (legal(G_C(F), name)[1] or len(name.split()) > 1 and not any(r is False for _, r in F)) else None   # a name with its legal form may differ by that form alone from one abroad
def everywhere(names): return {(c, n) for n in names for c in WORLD}
