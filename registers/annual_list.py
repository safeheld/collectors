"""Reads the list of companies a group owns out of its own yearly report (a PDF). A page counts only when it is plainly such a list: at least five lines that carry a company's name with its legal form, and one column of numbers from 0 to 100 in which 100 occurs.
rows(path) -> (names the report is about, most frequent first; [[line, "Subsidiaries", country line above, ""], ...]) in the form graph/build_esefgroups.py reads. Each line is: name | place | country | share%."""
import collections, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from esef_groups import FORM
NUM = re.compile(r"^[<>~≈]?\s?(\d{1,3}(?:[.,]\d{1,4})?)\s?%?\s?(?:\*{1,3}|(?:[,/ ]*\(?\d{1,2}\)[a-z]?)+|[a-z]\))?$"); BIG = re.compile(r"^[-–(]?\s?\d[\d.,' ]*\)?$|^[-–]$")
def text(path, limit=90):
    try: t = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", path, "-"], capture_output=True, timeout=limit).stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired: return []
    return t.split("\f")
def cells(l): return [c.strip() for c in re.split(r"\s{2,}|\t|(?<=\w)\s(?=\d{1,3}[.,]\d{1,4}\s?%?$)", l.strip()) if c.strip()]
named = lambda c: bool(FORM.search(c)) and len(c) <= 130 and bool(re.match(r"[\W\d]{0,6}[A-Za-zÀ-ž&\"“„]", c)) and len(c.split()) >= 2 and not c.rstrip().endswith((":", ";")) and not re.search(r"(?i)\b(?:and its|which|wurde|werden|sind|has been|was |der Gesellschaft|the company)\b", c)
def page(p):
    L = [l for l in p.split("\n") if l.strip()]; R = []; head = None; ind = lambda l: len(l) - len(l.lstrip()); left = sorted(ind(l) for l in L if (cells(l) or [""])[0:1] and named((cells(l) or [""])[0])); left = left[len(left) // 2] + 2 if left else 0
    for j, l in enumerate(L):
        C = cells(l); at = [i for i, c in enumerate(C) if named(c)]
        if not at:
            if len(C) == 1 and len(l.strip()) < 60 and ind(l) <= left and not re.search(r"\d", l): head = l.strip()   # a heading stands at the left edge; the second half of a long country name does not
            continue
        for k, i in enumerate(at):
            rest = C[i + 1:at[k + 1] if k + 1 < len(at) else None]; words = [c for c in rest if not NUM.match(c) and not BIG.match(c) and re.search(r"[^\W\d]", c)][:3]; nums = [c for c in rest if NUM.match(c) or BIG.match(c)]
            if any(re.match(r"\d{1,3}[.,]\d", c) for c in nums): nums = [c for c in nums if not re.match(r"\d{1,2}\)?$", c)]   # a footnote's number beside the share
            after = " ".join(L[j + 1:j + 3])
            if words and re.search(r"(?:^|, |\s)United$", words[-1]): words[-1] += " States" if re.search(r"\bStates\b", after) and not re.search(r"\bKingdom\b", after) else " Arab Emirates" if re.search(r"\bArab\b", after) else " Kingdom" if re.search(r"\bKingdom\b", after) else ""
            if words and re.search(r"People.?s$", words[-1]): words[-1] = "China"
            R.append((C[i], words, nums, head))
    if len(R) < 5: return []
    best = None
    for k in range(min(4, max((len(r[2]) for r in R), default=0))):   # the column of shares: nearly every value lies between 0 and 100, and 100 itself occurs
        V = [r[2][k] for r in R if len(r[2]) > k]; ok = [float(NUM.match(v)[1].replace(",", ".")) for v in V if NUM.match(v)]; ok = [v for v in ok if v <= 100]
        if len(ok) >= max(4, .9 * len(V)) and ok.count(100.0) >= max(1, .15 * len(ok)) and (best is None or len(ok) > best[1] * 1.3): best = (k, len(ok))
    if not best: return []
    many = sum(1 for r in R if len(r[2]) > best[0] and re.search(r"\d[.,]\d", r[2][best[0]])) > .5 * len(R); out = []
    for n, w, nums, h in R:
        m = NUM.match(nums[best[0]]) if len(nums) > best[0] else None; v = float(m[1].replace(",", ".")) if m else None
        if v is None or not 0 < v <= 100 or many and v == int(v) and v <= 20 and "%" not in nums[best[0]] and not re.search(r"[.,]\d", nums[best[0]]): continue   # a bare small whole number in a column of decimals is a footnote
        n = re.sub(r"^\s*(?:\(?\d{1,4}[).]?|[•▪■–-])\s+", "", n); n = re.sub(r"(?:\s*\(?\d{1,2}(?:[,/ ]\d{1,2})*\)|\*{1,3}|(?<=[a-z.])\d{1,2})$", "", n).strip()
        out.append([" | ".join([n, *w, f"{v:g}%"]), "Subsidiaries", h if h and len(h) < 60 else None, ""])
    return out
def rows(path):
    P = text(path); R = [r for p in P for r in page(p)]; C = collections.Counter(); every = " ".join(P)
    if not R: return [], []
    for m in re.finditer(r"(?<![\w&.-])((?:[A-ZÀ-Þ0-9][\w&.'’+-]*\s){1,6})(" + r"Aktiengesellschaft|(?:Gesellschaft\s)?mbH|AG(?:\s&\sCo\.\sKGaA)?|SE(?:\s&\sCo\.\sKGaA)?|KGaA|GmbH(?:\s&\sCo\.\sKG)?|e\.\s?V\.|eG|VVaG|KG|N\.V\.|NV|B\.V\.|BV|S\.A\.|SA|S\.p\.A\.|SpA|S\.L\.|PLC|plc|p\.l\.c\.|Ltd\.?|Limited|Inc\.?|Corporation|Corp\.?|A/S|ASA|AS|AB|Oyj|Oy|SAS|S\.A\.S\.|S\.C\.A\.|Berhad|Bhd|Holding|Group" + r")(?![\w])", re.sub(r"[ \t]+", " ", every.replace("\n", " \n "))): C[(m[1] + m[2]).strip()] += 1
    front = re.sub(r"\s+", " ", " ".join(P[:4])); had = {re.sub(r"\W+", "", r[0].split(" | ")[0]).lower() for r in R}; sq = lambda n: re.sub(r"\W+", "", n).lower()
    # who the report is about: [name, times named, named on the first pages, is itself in the list]. The builder decides; a company in the list is not the group's head
    top = [[n, k, n in front, any(h.startswith(sq(n)) for h in had)] for n, k in C.most_common(40) if k >= 2 and "\n" not in n][:14]; own = {sq(t[0]) for t in top if t[2] and t[1] >= 5}; R = [r for r in R if sq(r[0].split(" | ")[0]) not in own or len([1 for t in top if t[2] and not t[3]]) == 0]
    return top, [list(x) for x in dict.fromkeys(tuple(r) for r in R)]
if __name__ == "__main__":
    for f in sys.argv[1:]:
        N, R = rows(f); print("=====", os.path.basename(f), len(R), N[:5]); [print("  ", r) for r in R[:: max(1, len(R) // 14)][:15]]
