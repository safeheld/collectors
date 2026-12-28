"""One-person businesses: which builds hold them, when the register's name is the owner's own name, and the check that no personal detail is ever served.
Used by serve.py (at serving) and by check_one.py (the sample check before a build is served)."""
import collections, gzip, json, re, unicodedata
SOLO = re.compile(r"^(br-one-v1(-\d+)?|(au|ru|ua|cz|sk|ro|dk)-one-v1|[a-z]{2}-trader-v1|udyam-v1|fr-full-v1)$")   # fr-full-v1 also holds closed companies: only its records marked one_person are one-person businesses
LABEL = "One-person business"
# ---- personal details that must never be shown. Read over the words of a record (names, trading name, town), never over its official number
SEP = r"[ .\-/()*]{0,2}"
CPF = re.compile(r"(?<!\d)\d{3}[ .]?\d{3}[ .]?\d{3}[ .\-/]?\d{2}(?!\d)")
MASKED = re.compile(r"[*Xx#]{2,3}[ .]?\d{3}[ .]?\d{3}[ .\-/]?[*Xx#]{0,2}|(?<!\d)\d{3}[ .]?[*#]{3}[ .]?[*#]{3}[ .\-]?\d{2}|(?<!\d)\d{3}[ .]?\d{3}[ .]?\d{3}[ .\-/]?[*#]{2}")
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[A-Za-z]{2,}|\S@\S|\b(gmail|hotmail|outlook|yahoo)\s*\.?\s*com\b", re.I)
RUN = re.compile(r"(?<!\d)\+?\d(?:" + SEP + r"\d){7,}(?!\d)")   # eight digits or more with nothing but spaces and marks between them: a telephone, a date of birth or a personal number
PHONE = re.compile(r"\b(tel|fone|phone|telefone|celular|whats\w*|zap|mob|mobile|ph)\b\W{0,3}\+?\(?\d[\d ().\-]{5,}", re.I)
BIRTH = re.compile(r"(?<!\d)(0?[1-9]|[12]\d|3[01])[/.\-](0?[1-9]|1[0-2])[/.\-](19[2-9]\d|20[01]\d)(?!\d)|(?<!\d)(19[2-9]\d|20[01]\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?!\d)|\b(n[ée]e? le|nascid[oa] em|born on|d\.?o\.?b\.?)\b\W{0,3}\d", re.I)
STREET = re.compile(r"\b(rua|avenida|travessa|rodovia|rue|avenue|boulevard|chemin|impasse|allee|street|road|lane|drive|crescent|highway)\b[^,;]{0,40}\b\d{1,5}\b|\b\d{1,5}( ?(bis|ter))?,? (rue|avenue|boulevard|chemin|impasse|allee|(\w+ ){1,3}(street|road|lane|drive|crescent|highway|ave|rd))\b", re.I)
WORDS = ("name", "trading_name", "name_local", "name_en", "short_name", "city", "region", "legal_form", "activity")
BADKEY = re.compile(r"birth|dob|cpf|tax_|email|mail|phone|tel|fax|address|street|number|postcode|^cep$|^a1$", re.I)
flat = lambda s: unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
def real_cpf(d):   # the two check digits of a Brazilian personal tax number
    d = re.sub(r"\D", "", d)
    if len(d) != 11 or d == d[0] * 11: return False
    for n in (9, 10):
        if (sum(int(x) * (n + 1 - i) for i, x in enumerate(d[:n])) * 10 % 11) % 10 != int(d[n]): return False
    return True
def private(s):   # what kind of personal detail a piece of text holds
    s = flat(s); out = set()
    if len(s) < 5: return out
    m = CPF.search(s)
    if m: out.add("personal_tax_number_checked" if real_cpf(m.group()) else "eleven_digits")
    if MASKED.search(s): out.add("masked_tax_number")
    if EMAIL.search(s): out.add("email")
    if PHONE.search(s): out.add("phone")
    if BIRTH.search(s): out.add("birth_date")
    if RUN.search(s): out.add("eight_digits_or_more")
    if STREET.search(s): out.add("street_words_with_a_number")
    return out
def guard(e, st=None):   # the last look before a one-person business is served: a field with a personal detail in it is dropped; without its name the record is not served at all
    for k in [k for k in e if BADKEY.search(k)]: e.pop(k); st is not None and st.update(["field dropped: " + k])
    for k in WORDS:
        if e.get(k) and private(e[k]):
            if st is not None: st.update([f"{k} dropped"])
            if k == "name": return None
            e.pop(k)
    return e
# ---- is the register's name the owner's own name?
PART = {"DE", "DA", "DO", "DOS", "DAS", "E", "DI", "DEL", "D"}; TAIL = {"ME", "MEI", "EPP"}; NOONE = {"LTDA", "CIA", "EIRELI", "ESPOLIO", "HERDEIROS", "SUCESSORES", "SUCESSOR", "FILHOS", "IRMAOS"}   # words of a firm, an estate or a family, not of one owner
def br_words(get, near=range(32)):
    """Which words are used in people's names in Brazil: counted from the named partners of its companies, against how often the same words stand in one-person business names.
    A word far more common in business names than in people's names ("MODAS", "LANCHES") is a trade word. Always read from the same 32 of 256 files, so that every part of a run decides alike."""
    F, A, B, H = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(); np = nb = 0   # H: how often a word opens a business name
    for i in near:
        d = get(f"src/graph/br-v1-{i % 4}/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if '"kind":"person"' not in line or '"country":"BR"' not in line: continue
            w = _w(json.loads(line).get("name"))
            if w: F[w[0]] += 1; A.update(w); np += 1
        d = get(f"src/graph/br-one-v1-{i % 4}/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if line:
                w = _w(json.loads(line).get("name")); B.update(w); nb += 1
                if w: H[w[0]] += 1
    if np < 100_000 or nb < 100_000: return None   # not enough to judge by: no Brazilian name is then said to be the owner's
    ok = {w for w, n in A.items() if n >= max(15, np // 200_000) and B[w] / nb <= 4 * n / np}
    # A word far more common in business names than among partners is a trade word ("CONFECCOES"), unless it mostly opens the name: those are the first names of a younger generation ("KAMILLY"). Counted on 726,472 names on 28 December 2026: trade words open a name in 0 to 6 of 100 cases
    much = {w for w, n in B.items() if n >= max(12, nb // 100_000) and n / nb > 4 * (A[w] + .5) / np and w not in ok}; young = {w for w in much if len(w) > 2 and H[w] / B[w] >= .5} - NOONE
    return {"first": {w for w in ok if F[w] >= max(15, np // 200_000)} | young, "any": ok | young, "trade": (much - young) | NOONE, "people_read": np, "businesses_read": nb}
def _w(s): return re.sub(r"[^A-Z ]+", " ", flat(s).upper()).split()
def own_name(e, br=None):
    """True only where the name on the register is the owner's own. France and Australia: the reader took it from the register's fields for a person's first and last name.
    Brazil: a sole trader trades by law under his own name, in full or shortened, and may add his line of work (Civil Code, article 1156), so the register's one name field is the owner's unless a word in it is a trade word; a name shortened to initials is not counted."""
    c, src = e.get("country"), (e.get("ev") or {}).get("src")
    if not e.get("one_person"): return False
    if c == "FR" and src in ("fr-insee-sirene", "fr-recherche-entreprises") or c == "AU" and src == "au-abr" or c == "RU" and src == "ru-egrip" or src == "ua-edr-fop" or e.get("identity") == "number_withheld" and c in ("AR", "PE", "EC", "DO") or src == "co-rues-comerciantes": return True
    if src in ("cz-csu-res", "sk-rpo"): return not re.search(r"[-\u2013,(\"\u201e&+\d]", re.sub(r",\s*(Ph\.?D|CSc|MBA|DiS|Dr|LL\.?M|MSc|DrSc|MPA|BA)\.?.*$", "", str(e.get("name") or ""))) and len(str(e.get("name") or "").split()) <= 5
    if c != "BR" or not br: return False
    n = flat(e.get("name")).upper()
    if re.search(r"[^A-Z .'\-]", n): return False
    w = _w(n)
    while w and w[-1] in TAIL: w.pop()
    k = [x for x in w if x not in PART]
    return 2 <= len(k) <= 7 and len(w[0]) > 1 and len(k[0]) > 2 and (len(k[-1]) > 2 or k[-1] == "SA") and not any(x in br["trade"] for x in k if len(x) > 1) and (k[0] in br["first"] or any(x in br["any"] for x in k if len(x) > 1))
