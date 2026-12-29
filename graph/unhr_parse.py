"""Reads the tables of companies in four United Nations documents. No company name is written here except where a printed cell holds more than one, or prints a name the way only a reader can take apart; every name comes out of the document itself.
settlements(text) -> rows of a table of the settlement database; annexes(pdf) -> rows of annexes V and VI of the Myanmar report."""
import re
LET = r"\([a-j]\)(?:, ?\([a-j]\))*"; ROW = re.compile(rf"^(\s*)(\d{{1,3}})\.?\s+(\S.*?)\s*({LET})\s+(\S.*)$"); squash = lambda s: re.sub(r"\s+", " ", s or "").strip()
JUNK = re.compile(r"A/HRC/|Business enterprise|isted activity|paragraph|^\s*No\.|^\s*n°|Home State|State concerned|^\s*\d{1,2}\s*$|Annex I|^\s*(?:[A-D]|[IVX]+)\. ")
def rows(text):   # one table: [number, name, letters, country]; a name or a country may run on over the next lines
    out, cur = [], None
    for l in text.split("\n"):
        m = ROW.match(l)
        if m: a = l.index(m[3], m.end(2)); cur = [int(m[2]), [m[3]], m[4], [m[5]], a, l.index(m[4], a), l.index(m[5], l.index(m[4], a) + len(m[4]))]; out.append(cur); continue
        if not l.strip() or JUNK.search(l): cur = None if JUNK.search(l) else cur; continue
        if cur is None: continue
        if re.match(r"\s*(?:\d{1,2}|[a-m])?\s*(?:“|Formerly|Previously|“?Listed|Note:|a “)", l) or len(l) - len(l.lstrip()) < cur[4] - 6: cur = None; continue
        k = cur[6] - 4; n, c = l[:k].strip(), l[k:].strip()
        if n: cur[1].append(n)
        if c: cur[3].append(c)
    return [(n, squash(" ".join(a)), re.findall(r"[a-j]", l), squash(" ".join(c))) for n, a, l, c, *_ in out]
def mark(name, how):   # the footnote's mark, printed small in the document, stands against the name in the plain text
    m = re.search(r"(?<=[.)])\s?([a-m])$" if how == "letter" else r"(?<=[A-Za-z.])(\d{1,2})$", name); return (name[:m.start()].strip(), m[1]) if m else (name, None)
def notes(text):   # footnote mark -> the company's name in the earlier list
    return {k: squash(v) for k, v in re.findall(r"^\s*([a-m])\s+(?:Formerly|Previously listed as)\s+(.+?)\.?\s*$", text, re.M)}
def cut(text, a, b=None):   # from the last heading a to the first heading b after it
    i = [m.start() for m in re.finditer(a, text, re.M)][-1]; j = re.search(b, text[i + 5:], re.M) if b else None; return text[i:i + 5 + j.start()] if j else text[i:]
# ---- Myanmar: each column of the printed table begins at a fixed place on the page, so the words are read by their place
COLS = {"joint": [57, 85, 170, 255, 340, 397, 468], "ties": [57, 85, 170, 255, 340, 397, 468], "arms": [57, 85, 170, 255, 340], "sought": [57, 85, 170, 213, 383, 468]}
KEEP = {"joint": (3, 4, 1, 2, 5), "ties": (1, 2, 3, 4, 5, 6), "arms": (1, 3, 4), "sought": (1, 2, 3)}
def annexes(path):
    import pdfplumber; out = {k: [] for k in COLS}; kind = None
    with pdfplumber.open(path) as pdf:
        first = next(i for i, p in enumerate(pdf.pages) if i > 60 and "Joint venture partners" in (p.extract_text() or ""))
        for p in pdf.pages[first:]:
            W = [w for w in p.extract_words(extra_attrs=["size"]) if w["size"] > 9.6 and w["top"] > 60]; heads = []; at = {}
            for w in W: at.setdefault(round(w["bottom"] / 2), []).append(w)
            for y in sorted(at):   # the headings that open a table
                t = " ".join(w["text"] for w in sorted(at[y], key=lambda w: w["x0"])); k = "joint" if "Joint venture partners" in t else "ties" if "contractual or commercial ties" in t else "arms" if "transfer conventional arms" in t else "sought" if "has sought to procure" in t else None
                if k: heads.append((at[y][0]["top"], k))
            now = lambda y: next((k for t, k in reversed(heads) if t < y), kind)
            N = sorted((w["top"], int(w["text"])) for w in W if w["x0"] < 70 and w["text"].isdigit() and w["size"] < 10.4 and now(w["top"])); new = []
            for t, n in N: r = [n] + [[] for _ in COLS[now(t)][1:]]; out[now(t)].append(r); new.append((t, r, now(t)))
            for w in sorted(W, key=lambda w: (round(w["top"]), w["x0"])):   # a word belongs to the last number printed at or above it
                h = [x for x in new if x[0] <= w["top"] + 3]
                if not h or w["x0"] < 70 or w["size"] > 10.4 or now(w["top"]) != h[-1][2] or any(t - 14 < w["top"] < t + 26 for t, _ in heads): continue
                X = COLS[h[-1][2]]; h[-1][1][max(i for i, x in enumerate(X) if w["x0"] >= x - 3)].append(w["text"])
            kind = heads[-1][1] if heads else kind
    return {k: [(r[0], *(squash(" ".join(r[c])) for c in KEEP[k])) for r in v] for k, v in out.items()}
CC = {"Israel": "IL", "United States": "US", "United States of America": "US", "Netherlands": "NL", "Kingdom of the Netherlands": "NL", "France": "FR", "Luxembourg": "LU", "Spain": "ES", "Thailand": "TH", "China": "CN", "Germany": "DE", "Canada": "CA", "Portugal": "PT", "United Kingdom": "GB", "United Kingdom of Great Britain and Northern Ireland": "GB", "U.K.": "GB",
      "Hong Kong, SAR": "HK", "Hong Kong SAR": "HK", "Seychelles": "SC", "Republic of Korea": "KR", "Japan": "JP", "Viet Nam": "VN", "Singapore": "SG", "India": "IN", "Malaysia": "MY", "Belgium": "BE", "Taiwan Province of China": "TW", "Singapore and Lebanon": "SG", "France and Switzerland": "CH", "Democratic People’s Republic of Korea (DPRK)": "KP", "Philippines": "PH", "Russia": "RU", "Ukraine": "UA", "Norway": "NO", "South Africa": "ZA", "Austria": "AT"}
OWN = re.compile(r",?\s+(?:is |which |in |turn |are )*(?:partly |solely-?|beneficially-|\d[\d.]*% )*(?:owned subsidiary of|owned by|a subsidiary of|licensed to)\s+(?:the )?")
def split(cell):   # "A owned by B, which in turn is owned by C" -> [A, B, C]
    t = re.sub(r"^(?:\d+% |Unknown percentage )(?:owned |held )?by ", "", cell); lead = t != cell; t = re.sub(r"(\w)- (\w)", r"\1-\2", re.split(r" and \d+ ?%|\. Majority ", t)[0]); L = OWN.split(t); out = []
    for i, x in enumerate(L):
        x = re.sub(r"\s*\((?:registered[^)]*|Singapore|China|France|JTI)\)|, a China State Owned Enterprise|\s+group$", "", x).strip(" ,")
        for y in (re.split(r",\s+(?!Ltd|Inc|Co\b)|\s+and\s+(?:the\s+)?", x) if i > 1 and " and " in x else [x]): out.append((re.sub(r"\s+\.", ".", y).strip(), i > 0 or lead))
    return [(n if re.search(r"(?:Ltd|Inc|Co|Bhd|Corp)\.$", n) else n.rstrip("."), o) for n, o in out if n]
def myanmar(M):   # rows of the four lists -> (annex, number, company, country, is it a foreign partner or owner, through whom, relation, with, trade)
    out = []; land = lambda n, c, own: "SG" if re.search(r"Singapore|\bPte\b", n) else "MM" if re.search(r"^Myanmar|\(Myanmar\)", n) or not own and re.search("Myanmar|Yangon", n) else None if re.search(r"^M1 |^Alcazar", n) else c   # the row gives one country for the group: these stand elsewhere
    for n, cell, c, mm, w, sec in M["joint"]:
        mm = re.split(r", with a production| with MEHL| \(aka", mm)[0]
        for x, own in split(cell):
            if own or len(split(cell)) == 1: out.append(("V.A", n, x, land(x, CC.get(c), True), True, mm, "foreign partner in a joint venture", w, sec))
    for n, cell, c, how, w, sec, src in M["ties"]:
        if n == 3: continue   # a cable system, not a company
        if n == 38: x = re.search(r"now (\w+)", how)[1]; out.append(("V.B", n, x, "CH", True, None, how, w, sec)); continue   # the row names the Myanmar cement company; the foreign company stands in the next column
        L = split(cell)
        for i, (x, own) in enumerate(L):
            if n in (20, 32) and i == 0 or n == 40 and i or not x: continue   # a mine, and an association of banks
            c1 = land(x, CC.get(c), own); out.append(("V.B", n, x, "MM" if i == 0 and (len(L) > 1 and n not in (20, 28, 32, 40) or "DICA" in src and how.startswith("Operates in")) else c1, own, L[0][0] if own else None, how, w, sec))
    for n, cell, c, what in M["arms"]:
        for x in ([y.strip() for y in re.split(r",| and ", cell)] if n in (12, 16) else [cell]): out.append(("VI.A", n, re.sub(r"(\w)- (\w)", r"\1-\2", x), CC.get(c), True, None, what, None, None))
    for n, x, c, what in M["sought"]: out.append(("VI.B", n, x, CC.get(c), True, None, what.rstrip("( "), None, None))
    return out
