"""Finds which company a headline is about, in any script, from the names companies carry in Wikidata (one item per Legal Entity Identifier). Used by build_cases.py."""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(__file__)); from news_lang import nf, issues, NOSPACE
FORMS = set("""inc incorporated corp corporation ltd limited plc llc llp lp co company sa s.a ag se nv bv spa srl gmbh kgaa kg ab asa as a/s oyj oy abp aps sas sarl sca pjsc ojsc jsc cjsc pao oao ooo zao tbk pt bhd berhad kk kabushiki kaisha
 holding holdings group groupe grupo gruppe gruppo koncern the de cv sab saa ltda eireli dd ad doo kft nyrt zrt rt as sro spzoo sp z o.o pte pty tas aş anonim sirketi public joint stock
 ооо оао зао пао ао ат тов прат пат компания компания группа группа холдинг корпорация ад еад оод αε α.ε ανωνυμη εταιρεια ομιλος""".split())
CJK_FORM = re.compile(r"(股份有限公司|有限责任公司|有限責任公司|有限公司|股份公司|控股|集团|集團|株式会社|公司|\(株\)|㈜|주식회사|그룹|ホールディングス|グループ|ฯ|บริษัท|จำกัด|\(มหาชน\)|มหาชน)")
NOTCO = re.compile(r"university|universit|college|school|hospital|football|futbol|club$|\bfc\b|municipal|city of|ministry|government|parliament|newspaper|radio|television|museum|foundation|charity|council|police|airport authority|orchestra|church|diocese", re.I)
END = re.compile(r"(ого|ому|ами|ями|ах|ях|ов|ом|ой|ей|ем|ою|а|у|е|и|ы|ь|я|ю|о|й|ι|ο|υ|ος|ης|ας|η|α|ς)$")
def tok(s): return [t for t in re.split(r"[^\w&+]+", s.replace("'", " ")) if t]
def stem(t): return END.sub("", t) if len(t) >= 5 and re.match(r"[\u0370-\u04ff]", t) else t
def nospace(s): return bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0e00-\u0e7f]", s))
def cut(ts):
    while len(ts) > 1 and ts[-1] in FORMS: ts = ts[:-1]
    while len(ts) > 1 and ts[0] in FORMS: ts = ts[1:]
    return ts
class Index:
    def __init__(self, items):   # items: key -> {"n": [[lang, name, main]], "rank": bigger wins a shared name}
        c = collections.defaultdict(set); z = collections.defaultdict(set); self.lat = collections.defaultdict(set); self.main = {}
        for k, r in items.items():
            en = next((n for l, n, m in r["n"] if l == "en" and m), None) or (r["n"][0][1] if r["n"] else "")
            self.main[k] = en
            if NOTCO.search(en): continue
            for l, n, m in r["n"]:
                if len(n) > 70: continue
                if nospace(n):
                    x = CJK_FORM.sub("", nf(n)).strip()
                    if len(x) >= 2: z[x].add(k)
                else:
                    t = cut(tok(nf(n))); j = " ".join(stem(x) for x in t)
                    if len(j) >= 3 and not j.isdigit() and len(t) <= 6: c[j].add(k); 
                    if re.match(r"[a-z0-9]", j): self.lat[k].add(t[0])
        def pick(s):
            r = sorted(s, key=lambda k: -items[k].get("rank", 0)); return r[0] if len(r) == 1 or items[r[0]].get("rank", 0) > items[r[1]].get("rank", 0) else None
        self.a = {j: x for j, s in c.items() if (x := pick(s))}; self.z = collections.defaultdict(list)
        for x, s in z.items():
            k = pick(s)
            if k: self.z[x[:2]].append((x, k))
        for v in self.z.values(): v.sort(key=lambda x: -len(x[0]))
    def find(self, title, lang):
        """[(company key, name found, capitalised as a name)]: the longest name wins where names overlap"""
        out, t = [], nf(title)
        if nospace(t):
            i = 0
            while i < len(t) - 1:
                for x, k in self.z.get(t[i:i + 2], ()):
                    if t.startswith(x, i): out.append((k, x, True)); i += len(x) - 1; break
                i += 1
        raw = tok(title.replace("’", "'")); T = [stem(x) for x in (y for r in raw for y in tok(nf(r)) or [""])]
        if len(T) != len(raw): raw = T
        i = 0
        while i < len(T):
            for n in range(min(6, len(T) - i), 0, -1):
                k = self.a.get(" ".join(T[i:i + n]))
                if k: out.append((k, " ".join(T[i:i + n]), all(not w[0].islower() for w in raw[i:i + n] if len(w) > 3) and not raw[i][0].islower())); i += n - 1; break
            i += 1
        return out
class Trust:
    """How far a name can be trusted to mean the company in a given language: the share of headlines carrying it where the news feed itself also heard an organisation of that name."""
    def __init__(self, ix): self.ix, self.n, self.o = ix, collections.Counter(), collections.Counter()
    def heard(self, k, orgs):
        L = self.ix.lat.get(k) or (); return any(w in L for o in orgs for w in tok(nf(o))[:2])
    def see(self, k, name, lang, orgs): self.n[(name, lang)] += 1; self.o[(name, lang)] += self.heard(k, orgs)
    def ok(self, k, name, lang, cap, orgs):
        n, o = self.n[(name, lang)], self.o[(name, lang)]; long = len(name.split()) > 1 or nospace(name) and len(name) >= 4
        if not cap: return False
        if self.heard(k, orgs): return True
        return (n >= 5 and o / n >= (0.08 if long else 0.3)) or (long and n < 5)
# a warning about criminals using the company's name, or a crime that happened at a shop or branch, says nothing against the company
FAKE = re.compile(r"phishing|smishing|suplant|se hacen pasar|en nombre de|in nome di|finto|falso|falsa|fake|falsche|gefalschte|betrugsmasche|vorsicht|warnt|achtung|cuidado|alerta|attenzione|usurp|faux |se font passer|oszusci|podszywa|falszyw|namens|nep|sahte|adina|falsas|ложн|от имени|предупре|лжесотруд|假冒|冒充|假|防诈|防詐|사칭|なりすまし|偽|注意|หลอกลวง|แอบอ้าง|mao danh|gia mao|canh bao|mengatasnamakan|waspada|falso", re.I)
CORE = {"fraud", "bribery", "laundering", "cartel", "tax", "insider", "pollution", "greenwash", "strike", "forced", "workdeath", "harass", "rights", "breach", "recall", "insolvency"}
def accused(title, lang, name):
    """The issues a headline raises about the named company; empty when it is only a crime near its premises or a warning about impostors."""
    I = [k for k, _ in issues(title, lang)]
    if not I: return []
    t = nf(title, lang)
    if FAKE.search(t): I = [k for k in I if k not in ("fraud", "breach", "crime", "probe", "lawsuit")]
    if "crime" in I and not set(I) & (CORE - {"strike", "recall", "harass"} | {"fine"}): I = [k for k in I if k not in ("crime", "probe")]   # an arrest alone: a robbery, a driver, a customer
    return I
