"""How each case ended. A regulator's list says who was sued; the page behind each entry says whether the case was later dropped, settled or decided.
SEC litigation releases are joined by case number, so one case is one matter with its latest outcome instead of one line per release, and a release that announces a dismissal
is never counted as a charge. CFPB pages carry the later steps of the same case. Pages are kept (US government works, public domain) so each is read once."""
import collections, gzip, html, json, os, re, sys, time, urllib.request
SEC, CFPB = "US Securities and Exchange Commission", "US Consumer Financial Protection Bureau"; KEEP = "src/notices/case_pages.jl.gz"
UA = {"User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.com", "Accept-Encoding": "gzip"}
def page(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40); b = r.read(); b = gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
    if b[:4] == b"%PDF": return "PDF"
    s = b.decode("utf8", "ignore"); m = re.search(r"(?s)<main.*?</main>", s); s = m[0] if m else s
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<nav.*?</nav>", "", s)))).strip()[:6000]
PLAINW = {"the", "first", "american", "united", "national", "global", "international", "capital", "financial", "investment", "investments", "group", "securities", "trading", "bank", "new", "north", "south", "west", "east", "advisors", "partners", "management", "holdings", "company", "inc", "llc", "corp", "limited"}
def key(n): return re.sub(r"\W", "", re.sub(r"(?i)\b(inc|llc|l\.l\.c|corp|corporation|ltd|limited|lp|l\.p|llp|plc|co|company|n\.a|na)\b\.?", "", n.lower()))
def named(n, s):   # does the sentence name this company, or all the defendants
    w = [x for x in re.findall(r"[A-Za-z0-9&'\u2019-]+", re.sub(r"(?i)\b(inc|llc|corp|corporation|ltd|limited|lp|llp|plc|co|company)\b\.?", "", n)) if x]; k = next((x for x in w if len(x) > 2 and x.lower() not in PLAINW), None)
    if k and re.search(r"\b" + re.escape(k) + r"\b", s, re.I): return True
    return len(w) >= 2 and " ".join(w[:2]).lower() in s.lower()
def case(t):
    b = re.sub(r"(?i)^litigation release no\D{0,3}\d+", "", body(t))[:1800]
    m = re.search(r"(?<![\d/])(?:\d{1,2}[:\s-]\s?)?(\d{2}|(?:19|20)\d\d)\s?[-\u2013]\s?(?:(?:cv|civ|cr|ca|[a-z]{1,2})\.?\s?[-\u2013]?\s?)?0*(\d{2,6})\b(?![-\u2013/]\d)", b, re.I) or re.search(r"(?<!\d)(\d{2})\s?(?:cv|civ|c)\.?\s?0*(\d{2,6})\b", b, re.I)
    return f"{m[1][-2:]}-{int(m[2])}" if m else None
SENT = re.compile(r"(?<=[a-z\d)\"\u201d]\.)\s+(?=[A-Z\"\u201c])")
DROP = re.compile(r"announces? (?:the )?(?:joint stipulation[^.]{0,60})?dismissal of (?:its )?(?:civil|the|enforcement)|dismisses (?:its )?civil enforcement action|(?:joint )?stipulation[^.]{0,260}\bdismiss|voluntar(?:y|ily) dismiss|notice[^.]{0,40}dismiss|dismiss(?:ed|ing|al)[^.]{0,60}with prejudice|to dismiss, with prejudice", re.I)
NOTDROP = re.compile(r"dismiss(?:es|al of|ing)? (?:the |its |their )?(?:[\w']+ )?(?:appeal|monetary|claims? for|remaining|disgorgement|motion)|motions? to dismiss|(?:relief defendant|claims? against (?:the )?(?:individual|relief))|dismiss[^.]{0,40}\bappeals?\b|remaining claims", re.I)
DONE = re.compile(r"final judgment|consent(?:ed|s|ing)? to (?:the )?(?:entry|judgment|a )|without admitting or denying|agreed to (?:settle|pay|be)|has agreed|settled (?:the|its|his|charges|with|for|sec|commission)|settles|to settle|settlement (?:with|agreement|of (?:the|its) (?:action|case|charges))|permanently enjoin|default judgment|summary judgment|ordered[^.]{0,60}to pay|jury (?:found|returned|verdict)|(?:court|judge)[^.]{0,80}entered[^.]{0,40}judgment", re.I)
ALL = re.compile(r"\b(?:all|the|both|each|these|remaining|corporate|entity) (?:of the )?(?:remaining |corporate |entity )?defendants\b|\bdefendants (?:consented|agreed|were|have)", re.I)
MON = {"million": 1e6, "billion": 1e9}
def penalty(s):
    m = re.search(r"civil (?:money |monetary )?penalt(?:y|ies)(?: (?:totaling|totalling|in the amount))? of (?:approximately |more than )?\$\s?([\d,.]+)\s*(million|billion)?", s, re.I) or re.search(r"\$\s?([\d,.]+)\s*(million|billion)?\s+(?:civil )?(?:money |monetary )?(?:penalty|fine)", s, re.I)
    try: return round(float(m[1].replace(",", "").strip(".")) * MON.get((m[2] or "").lower(), 1)) if m else None
    except ValueError: return None
def body(t):
    m = re.search(r"Litigation Release No", t, re.I); return t[m.start():] if m and m.start() < 0.4 * len(t) else t
def outcome(t, n, cfpb=False):
    """dropped, settlement, judgment or None (still only a claim), and the penalty"""
    S = SENT.split(body(t)); how = None; amt = None; many = len(S) and not named(n, " ".join(S[:2])[:900])
    for s in S:
        if DROP.search(s) and not NOTDROP.search(s) and (named(n, s) or cfpb or ALL.search(s)): return "case_dropped", None
        if DONE.search(s) and (named(n, s) or cfpb or ALL.search(s)) and not re.search(r"parallel|criminal(?:ly)? (?:charge|case|action)|without prejudice|seeks|is seeking|asks the court|complaint seeks", s, re.I):
            how = "settlement" if how == "settlement" or re.search(r"consent|agreed|settle|without admitting", s, re.I) else "judgment"; amt = max(amt or 0, penalty(s) or 0) or None
    return how, amt
def dismissals():   # cases the SEC dropped and announced only in a press release: (date, title, link)
    out = []
    try: s = urllib.request.urlopen(urllib.request.Request("https://www.sec.gov/newsroom/press-releases?combine=dismissal&year=All&month=All", headers={"User-Agent": UA["User-Agent"]}), timeout=40).read().decode("utf8", "ignore")
    except Exception: return out
    for d, u, t in re.findall(r'(?s)<time datetime="(20\d\d-\d\d-\d\d)[^>]*>.*?<a href="(/newsroom/press-releases/20[^"]+)"[^>]*>(.*?)</a>', s):
        if re.search(r"dismissal of civil enforcement action", t, re.I): out.append((d, html.unescape(t).strip(), "https://www.sec.gov" + u))
    return out
def day(d): return time.strftime("%-d %b %Y", time.strptime(d, "%Y-%m-%d"))
def apply(R, store, st, most=400):
    """R: {key: row}. Rewrites SEC and CFPB rows that say charged or sued."""
    P = {}
    for l in gzip.decompress(store.get(KEEP) or gzip.compress(b"")).decode().split("\n"):
        if l: u, t = json.loads(l); P[u] = t
    mine = {k: r for k, r in R.items() if r[1] == SEC and "litigation" in r[6] and "admin" not in r[6] or r[1] == CFPB and (r[3] == "charged_or_sued" or r[3] == "settlement" and not r[5])}; want = [u for u in dict.fromkeys(r[6] for r in mine.values()) if u not in P]; st["case_pages_held"] = len(P); new = 0
    for u in want[:most]:
        try: P[u] = page(u); new += 1; time.sleep(0.15)
        except Exception as e: st["case_page_failed"] += 1
    if new: store.put(KEEP, gzip.compress("\n".join(json.dumps([u, t], ensure_ascii=False) for u, t in P.items()).encode())); st["case_pages_read"] += new
    G = collections.defaultdict(list)
    for k, r in mine.items():
        t = P.get(r[6])
        if not t or t == "PDF": st["case_without_page"] += 1; continue
        if r[1] == CFPB:
            how, amt = outcome(t, r[2], True); G[(r[1], key(r[2]), r[6])].append((k, r, how, amt))
        else: how, amt = outcome(t, r[2]); G[(r[1], key(r[2]), case(t) or r[6])].append((k, r, how, amt))
    gone = dismissals(); st["dismissals_by_press_release"] = len(gone)
    for g in G.values():
        g.sort(key=lambda x: x[1][0]); rank = {"case_dropped": 3, "settlement": 2, "judgment": 1, None: 0}; k, r, how, _ = max(g, key=lambda x: (rank[x[2]], x[1][0] if x[2] else "", ))
        amt = max((x[3] or 0 for x in g if x[2] == how), default=0) or None; first = g[0][1][0]; st["cases"] += 1; st["case_" + (how or "open").replace("case_", "")] += 1
        if how is None: k, r = g[0][0], g[0][1]
        pr = next((x for x in gone if r[1] == SEC and how != "case_dropped" and named(r[2], x[1]) and first < x[0] < str(int(first[:4]) + 6)), None)
        if pr: how = "case_dropped"
        for x in g:
            if x[0] != k: R.pop(x[0], None); st["releases_folded_in"] += 1
        r = list(r)
        if how is None and r[3] != "charged_or_sued": continue   # an order already recorded as settled stays so
        if how == "case_dropped": r[5] = None
        if pr: r[3], r[5], r[0], r[6], r[7] = how, None, pr[0], pr[2], f"Sued, as announced on {day(first)}. The regulator dropped the case on {day(pr[0])}."
        elif how:
            t = P[r[6]]; r[3] = how
            if r[1] == CFPB and how == "case_dropped":
                m = [x for x in re.findall(r"On ((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, 20\d\d),? [^.]{0,160}dismiss", t)]
                if m: d = time.strftime("%Y-%m-%d", time.strptime(m[-1], "%B %d, %Y")); r[7] = f"Sued on {day(first)}. The regulator dropped the case on {day(d)}."; r[0] = d
                else: r[7] = f"Sued on {day(first)}. The case was later dismissed."
            elif how == "case_dropped":
                f = re.search(r"filed (?:on )?((?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)[a-z]*)\.? (\d{1,2}), ((?:19|20)\d\d)", t[:1500]); r[7] = f"{'Sued on ' + f[2] + ' ' + f[1][:3] + ' ' + f[3] + '. ' if f else ''}The case was dismissed, as announced on {day(r[0])}."
            elif amt: r[5] = amt
        R.pop(k, None); R[(r[0], r[1], re.sub(r"\W", "", r[2].lower()), how or "")] = r
    return R
