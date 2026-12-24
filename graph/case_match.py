"""Finds which company a headline is about, in any script, from the names companies carry in Wikidata (one item per Legal Entity Identifier). Used by build_cases.py."""
import collections, os, re, sys
sys.path.insert(0, os.path.dirname(__file__)); from news_lang import nf, issues, NOSPACE
FORMS = set("""inc incorporated corp corporation ltd limited plc llc llp lp co company sa s.a ag se nv bv spa srl gmbh kgaa kg ab asa as a/s oyj oy abp aps sas sarl sca pjsc ojsc jsc cjsc pao oao ooo zao tbk pt bhd berhad kk kabushiki kaisha
 holding holdings group groupe grupo gruppe gruppo koncern the de cv sab saa ltda eireli dd ad doo kft nyrt zrt rt as sro spzoo sp z o.o pte pty tas aş anonim sirketi public joint stock
 ооо оао зао пао ао ат тов прат пат компания компания группа группа холдинг корпорация ад еад оод αε α.ε ανωνυμη εταιρεια ομιλος""".split())
CJK_FORM = re.compile(r"(股份有限公司|有限责任公司|有限責任公司|有限公司|股份公司|控股|集团|集團|株式会社|公司|\(株\)|㈜|주식회사|그룹|ホールディングス|グループ|ฯ|บริษัท|จำกัด|\(มหาชน\)|มหาชน)")
NOTCO = re.compile(r"university|universit|college|school|hospital|football|futbol|club$|\bfc\b|municipal|city of|ministry|government|parliament|newspaper|radio|television|museum|foundation|charity|council|police|airport authority|orchestra|church|diocese|united nations|senate|congress|\bcourt\b|treasury|central bank|national bank of|reserve bank|federal reserve|^bank of (?!america|new york|montreal|nova scotia|ireland|cyprus|china|communications|beijing|shanghai|queensland|baroda|india$|east asia|the philippine|hawaii|georgia|piraeus)|banco central|department|monetary fund|world bank|european (union|commission|investment bank)|\bcity\b(?! (developments|union|national|holdings|office))|republic of|stock exchange|borsa istanbul|commission$|agency$|authority$|news corp|associated press|reuters|xinhua|sina corp|sohu|netease|times company|bbc|federation|association$|party$|embassy|province|prefecture|\bstate of\b|army|navy|air force|nato$|unicef|unesco|red cross|parish|trade union|syndicat|senado", re.I)
END = re.compile(r"(ого|ому|ами|ями|ах|ях|ов|ом|ой|ей|ем|ою|а|у|е|и|ы|ь|я|ю|о|й|ι|ο|υ|ος|ης|ας|η|α|ς)$")
def tok(s): return [t for t in re.split(r"[^\w&+\u0900-\u0dff]+", s.replace("'", " ")) if t]
def stem(t): return END.sub("", t) if len(t) >= 5 and re.match(r"[\u0370-\u04ff]", t) else t
def nospace(s): return bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0e00-\u0e7f]", s))
def cut(ts):
    while len(ts) > 1 and ts[-1] in FORMS: ts = ts[:-1]
    while len(ts) > 1 and ts[0] in FORMS: ts = ts[1:]
    return ts
KATA = re.compile(r"[\u30a0-\u30ff]+")
class Index:
    def __init__(self, items):   # items: key -> {"n": [[lang, name, main]], "rank": bigger wins a shared name}
        c = collections.defaultdict(set); z = collections.defaultdict(set); self.lat = collections.defaultdict(set); self.main = {}; self.words = {}
        self.items = items; self.mains = {k: {CJK_FORM.sub("", nf(n)).strip() for l, n, m in r["n"] if m and nospace(n)} for k, r in items.items()}
        for k, r in items.items():
            en = next((n for l, n, m in r["n"] if l == "en" and m), None) or (r["n"][0][1] if r["n"] else "")
            self.main[k] = en; self.words[k] = cut(tok(nf(en)))[1:]
            if NOTCO.search(en): continue
            for l, n, m in r["n"]:
                if len(n) > 70: continue
                if nospace(n):
                    x = CJK_FORM.sub("", nf(n)).strip()
                    if len(x) >= 2: z[x].add(k)
                else:
                    t = cut(tok(nf(n))); j = " ".join(stem(x) for x in t)
                    if len(j) >= 3 and not j.isdigit() and len(t) <= 6 and max(map(len, t)) >= (3 if len(t) > 1 else 1): c[j].add(k); 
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
                    if t.startswith(x, i) and not (KATA.fullmatch(x) and (i and KATA.match(t[i - 1]) or i + len(x) < len(t) and KATA.match(t[i + len(x)]))): out.append((k, x, True)); i += len(x) - 1; break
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
COMMON = set("美國 美国 大陸 大陆 城市 全家 國家 国家 公司 香港 上海 北京 英國 英国 德國 德国 法國 法国 印度 韓國 韩国 越南 泰國 泰国 廣東 广东 深圳 台北 高雄 銀行 银行 醫院 医院 大學 大学 政府 生活 健康 時代 时代 國際 国际 亞洲 亚洲 歐洲 欧洲 美洲 大都會 光大 民生 太陽 太阳 天空 蘋果日報 東北 华北 華南 华南 华东 自由 和平 幸福 未来 未來 新鮮 一番 大阪 名古屋 神戸 京都 九州 北海道 四国 住友 三菱 新聞 新闻 央行 太平洋 中国 中國 日本 韓国 美国 台灣 大和 東京 三井 大众 大眾 长城 長城 中信 新浪 中央 平安 永豐 富邦 国連 联合 統一 统一 世界 东方 東方 朝日 毎日 読売 産経 日経 西部 南方 北方 東海 신한 우리 하나 국민 현대 대한 한국 농협 수협".split())
class Trust:
    """How far a name can be trusted to mean the company in a given language: the share of headlines carrying it where the news feed itself also heard an organisation of that name."""
    def __init__(self, ix): self.ix, self.n, self.o, self.low, self.all = ix, collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    def heard(self, k, orgs):   # the feed heard an organisation that carries this name and little else ("Los Angeles Police" is not "LOS")
        L = self.ix.lat.get(k) or ()
        for o in orgs:
            t = cut(tok(nf(o)))
            if t and t[0] in L and len(t) <= 1 + len(self.ix.words.get(k, ())): return True
        return False
    def see(self, k, name, lang, orgs, cap=True): self.n[(name, lang)] += 1; self.o[(name, lang)] += self.heard(k, orgs); self.all[name] += 1; self.low[name] += not cap
    def ok(self, k, name, lang, cap, orgs):
        n, o = self.n[(name, lang)], self.o[(name, lang)]; long = len(name.split()) > 1 or nospace(name) and len(name) >= 4
        if not cap or not long and self.low[name] > 0.08 * self.all[name]: return False   # an ordinary word in some language: hotel, star, los
        if orgs if isinstance(orgs, int) else self.heard(k, orgs): return True
        if nospace(name) and len(name) < 3: return n >= 5 and o / n >= 0.3 or self.ix.items[k].get("rank", 0) >= 1000 and (name in self.ix.mains.get(k, ())) and name not in COMMON
        return (n >= 5 and o / n >= (0.08 if long else 0.3)) or (long and n < 5)
# a warning about criminals using the company's name, or a crime that happened at a shop or branch, says nothing against the company
FAKE = re.compile(r"phishing|smishing|suplant|se hacen pasar|en nombre de|in nome di|finto|falso|falsa|fake|falsche|gefalschte|betrugsmasche|vorsicht|warnt|achtung|cuidado|alerta|attenzione|usurp|faux |se font passer|oszusci|podszywa|falszyw|namens|nep|sahte|adina|falsas|ложн|от имени|предупре|лжесотруд|假冒|冒充|假|防诈|防詐|사칭|なりすまし|偽|注意|หลอกลวง|แอบอ้าง|mao danh|gia mao|canh bao|mengatasnamakan|waspada|falso", re.I)
OKAY = re.compile(r"erlaubt|genehmig|freigab|grunes licht|approv|clears|aprueb|autoriz|autoris|feu vert|dà l'ok|via libera|zgod|zatwierdz|schval|onay|izin|одобр|разреш|批准|許可|承認|승인|goedgekeur|godkend|godkann|hyvaksy|jovahagy|aproba")
CORE = {"fraud", "bribery", "laundering", "cartel", "tax", "insider", "pollution", "greenwash", "strike", "forced", "workdeath", "harass", "rights", "breach", "recall", "insolvency"}
def accused(title, lang, name):
    """The issues a headline raises about the named company; empty when it is only a crime near its premises or a warning about impostors."""
    I = [k for k, _ in issues(title, lang)]
    if not I: return []
    t = nf(title, lang)
    if FAKE.search(t): I = [k for k in I if k not in ("fraud", "breach", "crime", "probe", "lawsuit")]
    if "cartel" in I and OKAY.search(t): I.remove("cartel")   # the competition office let a purchase through
    if "crime" in I and not set(I) & (CORE - {"strike", "recall", "harass"} | {"fine"}): I = [k for k in I if k not in ("crime", "probe")]   # an arrest alone: a robbery, a driver, a customer
    return I
