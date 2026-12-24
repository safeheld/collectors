"""Finds which company a headline is about, in any script, from the names companies carry in Wikidata (one item per Legal Entity Identifier). Used by build_cases.py."""
import collections, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__)); from news_lang import nf, issues, NOSPACE
FORMS = set("""inc incorporated corp corporation ltd limited plc llc llp lp co company sa s.a ag se nv bv spa srl gmbh kgaa kg ab asa as a/s oyj oy abp aps sas sarl sca pjsc ojsc jsc cjsc pao oao ooo zao tbk pt bhd berhad kk kabushiki kaisha
 holding holdings group groupe grupo gruppe gruppo koncern the de cv sab saa ltda eireli dd ad doo kft nyrt zrt rt as sro spzoo sp z o.o pte pty tas aş anonim sirketi public joint stock
 ооо оао зао пао ао ат тов прат пат компания компания группа группа холдинг корпорация ад еад оод αε α.ε ανωνυμη εταιρεια ομιλος""".split())
CJK_FORM = re.compile(r"(股份有限公司|有限责任公司|有限責任公司|有限公司|股份公司|控股|集团|集團|株式会社|公司|\(株\)|㈜|주식회사|그룹|ホールディングス|グループ|ฯ|บริษัท|จำกัด|\(มหาชน\)|มหาชน)")
NOTCO = re.compile(r"reconstruction and development|smithsonian|transparency international|doctors without|american society|heart association|university|universit|college|school|hospital|football|futbol|club$|\bfc\b|municipal|city of|ministry|government|parliament|newspaper|radio|television|museum|foundation|charity|council|police|airport authority|orchestra|church|diocese|united nations|senate|congress|\bcourt\b|treasury|central bank|national bank of|reserve bank|federal reserve|^bank of (?!america|new york|montreal|nova scotia|ireland|cyprus|china|communications|beijing|shanghai|queensland|baroda|india$|east asia|the philippine|hawaii|georgia|piraeus)|banco central|department|monetary fund|world bank|european (union|commission|investment bank)|\bcity\b(?! (developments|union|national|holdings|office))|republic of|stock exchange|borsa istanbul|commission$|agency$|authority$|news corp|associated press|reuters|xinhua|sina corp|sohu|netease|times company|bbc|federation|association$|party$|embassy|province|prefecture|\bstate of\b|army|navy|air force|nato$|unicef|unesco|red cross|parish|trade union|syndicat|senado", re.I)
END = re.compile(r"(ого|ому|ами|ями|ах|ях|ов|ом|ой|ей|ем|ою|а|у|е|и|ы|ь|я|ю|о|й|ι|ο|υ|ος|ης|ας|η|α|ς)$")
def tok(s): return [t for t in re.split(r"[^\w&+\u0900-\u0dff]+", s.replace("'", " ")) if t]
def stem(t): return END.sub("", t) if len(t) >= 5 and re.match(r"[\u0370-\u04ff]", t) else t
def nospace(s): return bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0e00-\u0e7f]", s))
def cut(ts):
    while len(ts) > 1 and ts[-1] in FORMS: ts = ts[:-1]
    while len(ts) > 1 and ts[0] in FORMS: ts = ts[1:]
    return ts
KATA = re.compile(r"[\u30a0-\u30ff\u3099\u309a]+")   # with the voicing marks that follow a letter once a name is taken apart
WORDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "common_words.json")))   # company names that are also cities, or ordinary words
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
# a company's short name that is more often a piece of other names, a person or a place
VAGUE = set("第一 迪尔|national bank|first bank|commercial bank|central bank|state bank|union bank|city bank|real estate|real estate investment|american capital|american financial|american insurance|investment partners|financial trust|european investment|capital credit|quantum financial|total service|royal academy|art institute|mercy health|partners financial services|paul mitchell|mark cuban|vincent bollore|douglas county|via alta|open gate|star insurance|southern union|royal foods".replace("第一 ", "第一|").split("|"))
TOWN = re.compile(r"^\w+ (?:texas|ohio|kansas|michigan|oregon|california|florida|iowa|nebraska|ne|illinois|georgia|virginia|colorado|arizona|nevada|montana|utah|maine)$")
# made-up names that can only mean the company, although the news feed's own list of organisations does not know them: Wirecard, Coinbase, Revolut, Stellantis. Read one by one on 24 December 2026
# (graph/coined.py finds new ones: not a word, not a place, not a surname in the US census, nearly always written with a capital)
COINED = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "coined_names.json"))))
# names the feed hears as an organisation, but which in these headlines are more often a news agency, a person, a place or an event
NOTONE = set("bloomberg yahoo oecd christie morrison pearson eaton cnc antofagasta ryder zenith iff ecl schiphol ajc weltwirtschaftsforum ncmec hhmi aaas jdi iai hii tatra mcdonald sgi moog autobank maaf rover fortis ocde kronos axiom kerry thomson kaufmann tommy nationalbank acme icom lovisa angi robertet arauco klockner wilcox oneida albert trimble egmont tellin fidesa omnicare essel sanyo cepi shaftesbury cymer mitsui budweiser caltech belvedere biomar sonoco lear aetna".split())
OTHER = {"amazon": re.compile(r"(?i)rain ?forest|deforest|indigen|river|tribe|brazil|basin|jungle|forest|colombia|peru|bolivia|climate|gold min|illegal min|amazoni|selva|floresta|foret|regenwald"), "apple": re.compile(r"(?i)juice|orchard|cider|fruit|sauce|cinnamon|grower|big apple|\bpie\b|valley"),
         "fiat": re.compile(r"(?i)fiat (?:money|currenc|crypto|on|off)"), "celsius": re.compile(r"(?i)degree|grad|temperat|heat|\d ?(?:°|celsius)"),
         "ferrari": re.compile(r"(?i)\bf1\b|formula|grand prix|\bgp\b|leclerc|vettel|hamilton|sainz|raikkonen|alonso|binotto|vasseur|verstappen|red bull|mclaren|mercedes|scuderia|racing|race|podium|qualif|strategy|pole|monza|monaco|stolen|theft|crash|driver|driving"),
         "prada": re.compile(r"(?i)diet prada|jaya|\bpolitician\b"), "netflix": re.compile(r"(?i)ending explained|season \d|episode|documentary|docuseries|trailer|\bcast\b|true story|what to watch|review:|based on"), "tesla": re.compile(r"(?i)attacks? on tesla|tesla (?:attacks|vandal\w*|arson)|vandal|arson|nikola tesla|set (?:on )?fire to"), "kingfisher": re.compile(r"(?i)airline|mallya|india|crore|beer|pilot"), "tomtom": re.compile(r"(?i)vanderpump|sandoval|schwartz|restaurant|bar\b"), "alcon": re.compile(r"(?i)entertainment"),
         "sikorsky": re.compile(r"(?i)helikopter|helicopter|crash|satilan"), "grubhub": re.compile(r"(?i)order"), "deliveroo": re.compile(r"(?i)stabb|killed|attacked"), "gopro": re.compile(r"(?i)camera|pahalgam|footage|video"), "monaco": re.compile(r"(?i)strategy")}
BRANDS = {n.lower(): re.compile(r["need"], re.I) for r in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "brands.json"))) if r.get("need") for n in r["n"]}   # a brand that is also a word, a ship's monster or a detective needs its business in the headline
def other(name, title): return name in OTHER and bool(OTHER[name].search(title)) or name in BRANDS and not BRANDS[name].search(title)   # the river, the fruit, the money or the temperature
class Trust:
    """How far a name can be trusted to mean the company in a given language: the share of headlines carrying it where the news feed itself also heard an organisation of that name."""
    def __init__(self, ix): self.ix, self.n, self.o, self.low, self.all = ix, collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(); self.mix, self.small = collections.Counter(), collections.Counter()
    def heard(self, k, orgs):   # the feed heard an organisation that carries this name and little else ("Los Angeles Police" is not "LOS")
        L = self.ix.lat.get(k) or ()
        for o in orgs:
            t = cut(tok(nf(o)))
            if t and t[0] in L and all(x in self.ix.words.get(k, ()) or x in FORMS for x in t[1:]): return True   # "Columbia University" is not Columbia Sportswear
        return False
    def see(self, k, name, lang, orgs, cap=True): self.n[(name, lang)] += 1; self.o[(name, lang)] += self.heard(k, orgs); self.all[name] += 1; self.low[name] += not cap
    def ok(self, k, name, lang, cap, orgs):
        if name in VAGUE or name in NOTONE or TOWN.search(name): return False
        n, o = self.n[(name, lang)], self.o[(name, lang)]; long = len(name.split()) > 1 or nospace(name) and len(name) >= 4
        # an ordinary word in some language (hotel, star, los) is often written small in a headline that has capitals. A headline printed all in small letters says nothing about the name: counting those
        # shut out Boeing, Google and Volkswagen until 24 December 2026
        ordinary = self.small[name] > 0.08 * self.mix[name] if self.mix[name] >= 5 else self.low[name] > 0.08 * self.all[name]
        if not cap or not long and ordinary: return False
        if name in COINED: return True
        f, z, r = WORDS["zh"].get(name, 0), WORDS["w"].get(name, 0), o / max(n, 1)   # a city, or a word people use every day, means the company only where the feed mostly hears an organisation
        if name in WORDS["place"] and not (n >= 20 and r >= 0.8) or f >= 2000 and r < 0.85 or f >= 100 and r < 0.2 or z >= 5 and r < 0.6 or z >= 4 and r < 0.35: return False
        if orgs if isinstance(orgs, int) else self.heard(k, orgs): return True
        if nospace(name) and len(name) < 3 and self.ix.items[k].get("rank", 0) < 1000 and name not in self.ix.mains.get(k, ()): return False
        if nospace(name) and len(name) < 3: return n >= 5 and o / n >= 0.3 or self.ix.items[k].get("rank", 0) >= 1000 and (name in self.ix.mains.get(k, ())) and name not in COMMON
        return (n >= 5 and o / n >= (0.08 if long else 0.3)) or (long and n < 5)
# a warning about criminals using the company's name, or a crime that happened at a shop or branch, says nothing against the company
FAKE = re.compile(r"scams? targeting|scam (?:alert|text|email|call)|dolandiriciligi engel|opinion: fraud|phishing|smishing|suplant|se hacen pasar|en nombre de|in nome di|finto|falso|falsa|fake|falsche|gefalschte|betrugsmasche|vorsicht|warnt|achtung|cuidado|alerta|attenzione|usurp|faux |se font passer|oszusci|podszywa|falszyw|namens|nep|sahte|adina|falsas|ложн|от имени|предупре|лжесотруд|假冒|冒充|假|防诈|防詐|사칭|なりすまし|偽|注意|หลอกลวง|แอบอ้าง|mao danh|gia mao|canh bao|mengatasnamakan|waspada|falso", re.I)
OKAY = re.compile(r"erlaubt|genehmig|freigab|grunes licht|approv|clears|aprueb|autoriz|autoris|feu vert|dà l'ok|via libera|zgod|zatwierdz|schval|onay|izin|одобр|разреш|批准|許可|承認|승인|goedgekeur|godkend|godkann|hyvaksy|jovahagy|aproba")
CORE = {"fraud", "bribery", "laundering", "cartel", "tax", "insider", "pollution", "greenwash", "strike", "forced", "workdeath", "harass", "rights", "breach", "recall", "insolvency"}
PLATFORM = set("facebook instagram whatsapp messenger tiktok youtube google gmail telegram twitter linkedin snapchat amazon shopify ebay paypal etsy alibaba aliexpress wechat 微信 抖音 快手 微博 line zoom netflix spotify uber airbnb booking roblox discord apple iphone visa mastercard microsoft outlook zalo viber vk zelle venmo фейсбук гугл телеграм вконтакте فيسبوك انستغرام واتساب جوجل غوغل フェイスブック 臉書 脸书 谷歌 구글 페이스북 네이버 카카오 naver kakao lazada shopee tokopedia mercado olx".split())
CARS = set("honda toyota bmw audi mercedes benz ford tesla hyundai kia nissan mazda porsche volvo renault peugeot citroen fiat skoda seat opel dacia chevrolet jeep subaru suzuki yamaha harley ferrari lamborghini maserati lexus jaguar volkswagen mitsubishi isuzu byd geely 奔驰 奔馳 宝马 寶馬 奥迪 奧迪 本田 丰田 豐田 特斯拉 福特 保时捷 保時捷".split())
LUXE = CARS | set("rolex gucci prada dior chanel hermes louis cartier versace burberry omega patek audemars michelin balenciaga fendi".split())
SEIZED = re.compile(r"seiz|forfeit|confiscat|sequestr|incauta|saisi|beschlagnahm|zajet|zabavil|ele geciril|изъя|арестован\\w+ имуществ|δεσμε|κατασχ|handbag|\\bbags?\\b|watches|luxury (?:cars?|goods|vehicles?|items)|limuz|star establishment|starred".replace("\\\\", "\\"))
SHORT = set("ibm ubs bmw bmo skt hpe p&g jbs kfc ups gsk bhp rwe ing dhl cvs amd h&m eni sap abb 3m rbs rbc cibc td lg kia bp gm ge hp vw boa rtx bae aig axa kpn edf eon e.on tui lvmh htc zte byd msc cma jll pwc ey kpmg tcs hcl sbi lic itv bt ee o2 lot sas klm tap iag aon wpp".split())
STREETX = re.compile(r"stolen|stole|carjack|crash|collision|hit and run|hit-and-run|driver|motorist|police|chase|robber|theft|thief|killed|dies|suspect|unfall|fahrer|polizei|gestohlen|diebstahl|accident|conducteur|voiture volee|chauffard|volante|robad|robo|choque|conductor|accidente|ladron|rubat|incident|sequestrat|roubad|acidente|motorista|motociclist|calint|kaza|surucu|polis|угон|дтп|водител|авари|kradz|wypad|kierowc|pijan|furt|sofer|车祸|車禍|肇事|酒驾|酒駕|撞|司機|司机|盗|竊")
CLAIM = re.compile(r"^\W*(?:\w+\W+){0,2}?(?:sues|suing|files? (?:\w+ ){0,2}(?:law)?suit|takes \w+ to court|demanda a|demando a|denuncia a|querella contra|poursuit|attaque|porte plainte|assigne|verklagt|klagt gegen|reicht klage|geht gegen|fa causa|denuncia|querela|processa|move acao|aciona|подал|потребова|требует|обжалова|обратил|подает|подаст|намерен подать|dava act|dava ac|suc duyurusu|pozywa|pozwa|oskarza|daa in judecata|klaagt|spant|stamt|stamn|起诉|起訴|提告|控告|状告|狀告|を提訴|提訴|고소|제소|kien|gugat|menggugat)", re.I)
ONIT = re.compile(r"(?:\bon|\bto|\bvia|\bthrough|\busing|\bover|\bin|\bfrom|\bby|\bbacked by|\bowned by|\ben|\bpor|\btraves de|\bsur|\bauf|\buber|\bbei|\bsu|\bsulla|\bsul|\btramite|\bpelo|\bpela|\bno|\bna|\bpe|\bprin|\bop|\bpa|\bв|\bна|\bчерез|\bу|\bprzez|\btrang|\bqua|\btren|\bdi|\blewat|\bعبر|\bعلى|\bfake|\ballege\w*|在|用|透過|通过|經由|利用|假冒)\s*(?:the |la |el |le |los |une? |das |dem |der )?$", re.I)
GIVEN = set("aaron adam adrian alan albert alex alexander alice alison allen amanda amy andre andrea andrew andy angela ann anna anne anthony antonio arthur ashley barbara ben benjamin bernard beth betty bill billy bob bobby brad brandon brenda brett brian bruce bryan carl carlos carol caroline carolyn catherine charles charlie charlotte chris christian christina christine christopher cindy claire colin connor craig cynthia dan daniel danny dave david dawn dean deborah debra dennis derek diana diane don donald donna doug douglas dylan ed eddie edward elaine eleanor elizabeth ellen emily emma eric erica erin ethan eva evan evelyn frances francis frank fred gareth gary george gerald gina glenn gloria gordon grace graham grant greg gregory hannah harold harry heather helen henry howard hugh ian irene isaac jack jackie jacob jacqueline jake james jamie jane janet janice jason jay jean jeff jeffrey jennifer jenny jeremy jerry jesse jessica jill jim jimmy joan joe joel john johnny jon jonathan jordan jose joseph josh joshua joyce juan judith judy julia julian julie justin karen kate katherine kathleen kathryn katie keith kelly ken kenneth kevin kim kimberly kyle larry laura lauren lawrence lee leo leonard leslie liam linda lisa logan louis louise lucas lucy luis luke lynn marc marcus margaret maria marie marilyn mario marion mark martha martin mary mason matt matthew megan melissa michael michelle miguel mike mohamed mohammed molly monica nancy naomi natalie nathan neil nicholas nick nicola nicole nigel noah norman olivia oliver oscar pamela pat patricia patrick paul paula pedro peggy peter phil philip phillip rachel ralph ray raymond rebecca richard rick ricky rob robbie robert robin rod roger ron ronald rose ross roy ruby russell ruth ryan sally sam samantha samuel sandra sara sarah scott sean sharon shawn sheila shirley simon sophia sophie stacy stanley stephanie stephen steve steven stuart sue susan suzanne sylvia tammy tara ted teresa terry theresa thomas tim timothy tina todd tom tommy toni tony tracy tyler valerie vanessa vernon veronica victor victoria vincent virginia walter wanda warren wayne wendy wesley will william zachary zoe".split())
TELLS = re.compile(r"\brecalls? (?:the )?(?:\w+ )?(?:incident|moment|how|when|being|crash|day|time|horror|working|night|scene|life|years?)\b|\b(?:wife|husband|witness|eyewitness|mother|father|survivor|passenger|actor|actress|star|player|coach)\b.*\brecalls\b")
AID = re.compile(r"\b(?:helps?|help to|aids?|blocks?|blocked|blokker\w*|joins?|partners?|teams? up|launch\w*|unveils?|tool|uses? ai|using ai)\b.*\b(?:bust|fight|stop|prevent|curb|tackle|combat|cut|cutting|reduce|detect|end|against)\w*\b")
flat = lambda s: re.sub(r"[^\w&+\u0900-\u0dff]+", " ", s).strip()
def segment(t, name):   # a round-up headline carries several stories: only the one that names the company counts
    P = re.split(r"[;；|｜丨]| / |／", t); return next((x for x in P if name in flat(x)), t) if len(P) >= 3 else t
# a law firm looking for shareholders to represent is an advertisement, not an investigation: it runs after every fall in a share price
ADVERT = re.compile(r"\b(?:llp|llc|pllc|p\.? ?c\.?|p\.? ?a\.?)\b.{0,60}\binvestigat|investigat\w*.{0,60}\bon behalf of|attorneys? encourage|law (?:firm|offices?|group)\b.{0,40}\b(?:investigat|announc|remind|encourag)|(?:shareholder|investor|stock) (?:alert|notif\w*|reminder|update)|class action (?:reminder|filed|lawsuit (?:has|on behalf|behalf|filed))|deadline (?:alert|reminder)|act now|lost money|louisiana attorney general,? kahn|by former louisiana|legal notice|investigation (?:alert|update|initiated|continued)|announces (?:an? )?investigations?\b.{0,40}\b(?:of|on|into)\b|breaking investigation|fraud (?:notice|news)|sued for securities|securities fraud:|loses? money on|"
                    r"fields kupka|halper sadeh|bragar eagel|monteverde|rowley law|johnson (?:fistel|weaver)|rigrodsky|pomerantz|rosen law|levi & ?korsinsky|levi korsinsky|faruqi|kahn swick|bernstein liebhard|glancy|schall law|robbins (?:geller|llp|arroyo)|gross law|berger montagu|hagens berman|kirby mcinerney|bronstein|portnoy law|holzer|kuznicki|federman|kessler topaz|berman tabacco|dicello|gibbs law|bfa law|lowey dannenberg|wolf haldenstein|scott ?\+ ?scott|howard g\.? smith|frank r\.? cruz|lifshitz|gainey mckenna|brower piven|arons ?& ?arons|arons arons|\brm law|j w investigates|\bgpm\b|wolf popper|klein law|labaton|zhang investor|block & levit")
# words that carry "investigation" or "contamination" and accuse nobody: a new medicine, soil tests before a wind farm, a review of a purchase, a share of people who met a fraud
STUDY = re.compile(r"investigational|clinical (?:trial|stud|hold)|phase (?:\d|i+)\b|fast track designation|(?:site|soil|ground|geotechnical|seabed|marine|feasibility) investigation|investigation (?:contract|services|works)|ground investigation|pfas investigation and|decryptor|ransomware (?:risk assessment|report|survey|trends)|air pollution control|activated carbon|fraud (?:reduction|prevention|detection|solution|index|risk (?:decreas|increas|index))|(?:reduce|reduces|lower|lowers|cut) (?:iban |payment |card )?fraud")
MERGER = re.compile(r"\b(?:acqui\w+|merger|merge|takeover|buyout|purchase of|deal|bid for|remed(?:y|ies)|tie-up|joint venture|fusion|ubernahme|rachat|adquisicion|acquisizione|fusione|overname)\b")
WRONG = re.compile(r"\bfin(?:e|es|ed|ing)\b|abus\w+|cartel|price[- ]fix|collu\w+|monopol\w+|charged|guilty|lawsuit|\bsue[sd]?\b|\bsuing\b|gun[- ]jump|jumping (?:the )?gun|breach\w*|raid\w*|multa|amende|bu(?:ss|ß)geld|sanc[tz]ion\w*|boete|insider|bribe\w*|corrupt\w*|fraud|market abuse")
SHARE = re.compile(r"\d ?%|\d per ?cent|\d percent|\d prozent|\d por ciento|\d pour cent|one in (?:three|four|five|six|ten)|(?:a|more than a|over a) (?:third|quarter|half) of|half of|survey|\bstudy\b|studie|etude|estudio|sondage|umfrage|\bfinds\b|report (?:finds|reveals|shows|uncovers)|annual (?:\w+ )?report|research (?:finds|apt|shows)|whitepaper")
# these companies publish about other people's break-ins and frauds: their name in such a headline is mostly the source
SOURCE = set("eset sophos fortinet avast kaspersky mcafee symantec norton crowdstrike proofpoint mandiant fireeye bitdefender zscaler akamai cloudflare cisco ibm verizon google microsoft deloitte kpmg pwc ey accenture ipsos gartner experian lexisnexis bankrate corelogic opentext netapp qualys splunk okta nielsen cerved transunion sift feedzai group-ib f-secure withsecure rapid7 tenable".split()) | {"trend micro", "check point", "palo alto networks", "ernst & young", "ernst young", "booz allen", "kroll"}
HIT = re.compile(r"^\W*(?:s\W|inc\W|corp\W|\w+ )?\W*(?:was|is|been|has been|says (?:it|its|own)|confirm\w*|admit\w*|disclos\w*|suffer\w*|hit|hacked|breach\w*|data (?:breach|leak)|leak\w*|customers?|employees?|staff|source code|ransomware attack|cyber ?attack|sued|fined|fires?|to pay|agrees|settles?|must|faces?|accused|charged|under|reveals? (?:it|data|breach)|denies|flaw|zero-day|vulnerab\w*|firewalls?|users?)\b")
HITB = re.compile(r"(?:hack(?:ed|s|ers? (?:hit|breach\w*|attack\w*|exploit\w*))?|breach(?:ed|es)?|attack(?:ed|s)?|hits?|fin(?:e|es|ed)|sue[sd]?|suing|against|at|from|stolen from|accus\w+|charg\w+|probe[sd]?|investigat\w+|leak\w*|target\w*|exploit\w*)(?: (?:the|big four|auditors?|accountants?|consultants?|giant|firm|\w+ giant|\w+ firm))?\s*$")
OWN = re.compile(r"\bits (?:own )?(?:\w+ ){0,3}(?:source code|networks?|systems?|e-?mails?|accounts?|staff|employees?|servers?|customers?|clients?|executives?)\b|senior leadership|gained access to|accessed (?:e-?mails|its)|\bown (?:network|systems|employees|staff)")
SETTLED = re.compile(r"settle\w*|penalt\w*|\bcourt\b|\bjudge\b|regulator|watchdog|class action|compensat\w*|\bfine[sd]?\b|承认|承認|遭受|被罚|被罰")
def idle(t, f, name, I, before, after):
    """A headline that names the company and an issue, and accuses nobody: an advertisement of a law firm, a study, a medicine on trial, a purchase waiting for the competition office."""
    if ADVERT.search(t) or STUDY.search(t): return []
    S = set(I); at = t.find(name)
    if S <= {"cartel", "probe", "legal"} and MERGER.search(t) and not WRONG.search(t): return []   # the review every large purchase goes through
    if S & {"breach", "fraud", "crime", "harass", "pollution", "rights", "recall"} and not S & {"fine", "lawsuit"}:
        if SHARE.search(t) and (name in SOURCE or not S - {"breach", "fraud"} and not HIT.search(after) and not HITB.search(before)): return []
        if name in SOURCE and (OWN.search(t) or SETTLED.search(t)): return I
        if name in SOURCE and S & {"breach", "fraud"} and not HIT.search(after) and not HITB.search(before): return []
        if re.search(r"it'?s a scam|offered a .{0,3}free|scams? (?:using|involving)|using .{0,25}name", t) : return []
        if S <= {"fraud", "breach", "crime"} and re.search(r"\b(?:shopper|customer|pensioner|couple|mum|dad|woman|man|grandmother|victim)s?(?:'s)?\b.{0,40}\b(?:scam|fraudster|steal|stole|tricked|anger|warning|lost)", t): return []   # a customer met a thief
        if re.match(r"\W*(?:-?backed|-linked|-?owned) (?:universit|school|startup|start-up)", after): return []
    return I
def accused(title, lang, name):
    """The issues a headline raises about the named company; empty when it is only a crime near its premises, a warning about impostors, something done on its platform or in its cars, or a case the company itself brought."""
    t = segment(nf(title, lang), name); I = [k for k, _ in issues(t, lang)]
    if not I: return []
    f = flat(t); at = f.find(name); before, after = f[:max(at, 0)], f[at + len(name):] if at >= 0 else ""; first = name.split()[0]; hard = {"fine", "lawsuit", "probe"} & set(I)
    if len(name.split()) <= 2 and before.split() and before.split()[-1] in GIVEN and first not in GIVEN and lang not in NOSPACE: return []   # "Aaron Carter's estate": a person's surname
    if len(name) <= 3 and name.isascii() and name not in SHORT: return []   # three letters mean too many things
    if first in LUXE and SEIZED.search(t) and "recall" not in I and not re.search(r"fines?\b|fined|multa|amende|bu(?:ss|ß)geld", t): return []   # a criminal's car, watch or bag
    if re.match(r"\W*(?:fires?|babies|wildfire|blaze)\b", after): return []
    if "recall" in I and TELLS.search(t): I.remove("recall")   # somebody remembers something
    if lang == "eng" and AID.search(t) and not hard: return []   # the company is helping
    if not after.strip() and not hard and re.search(r"[:\u2013\u2014]\s*" + r"\W+".join(map(re.escape, name.split())) + r"\W*$", t): return []   # "AI makes attacks costlier: Munich Re": it is the one commenting
    if "insolvency" in I and re.search(r"도덕적 ?파산|moral(?:ly)? bankrupt|bankrupt(?:cy)? of ideas|道德破产|道德破產", t): I.remove("insolvency")   # a figure of speech
    if re.search(r"нов\w+ схем\w+|переведенн\w+ (?:на счета )?(?:телефонн\w+ )?мошенник|возврат\w* .{0,30}мошенник|(?:раскрыл|назвал|рассказал|предупред)\w* .{0,45}мошенник|防堵|攔阻|拦截|防范|防範|打击.{0,4}(?:诈骗|詐騙)|打擊.{0,4}詐騙|반환|反诈|反詐|协助.{0,12}警方|協助.{0,12}警方", t): I = [k for k in I if k not in ("fraud", "crime", "probe")]   # the company warns, pays back or helps the police
    if FAKE.search(t): I = [k for k in I if k not in ("fraud", "breach", "crime", "probe", "lawsuit")]
    if first in ("boeing", "airbus") and re.match(r"\W*(?:[abm]?\d{3}|dreamliner|max\b|jets?\b|planes?\b|aircraft|helicopter|flight|avi[oó]n)", after) and not hard - {"probe"}: return []   # what happened to an aircraft of that make
    if first in ("boeing", "airbus") and re.search(r"\b(?:\d+|two|three|four|five|six|deux|trois|quatre|cinq|six|dos|tres|cuatro|cinco|zwei|drei|vier|funf|due|tre|quattro|cinque)\s*$", before) and re.match(r"\W*[ab]?\d{3}", after): return []   # "the sale of five Boeing 777": the goods in somebody else's case
    if "cartel" in I and re.search(r"[垄壟]断地位|[垄壟]斷地位", t) and not re.search(r"滥用|濫用|罚|罰|调查|調查|诉|訴", t): I.remove("cartel")   # a strong place in the market is not a case
    if lang == "eng" and re.search(r"\b(?:joins?|to join|joined|assists?|helps? with|cooperat\w+ with|supports?)\b.*\b(?:probe|investigation|inquiry)\b", t) and "fine" not in I: I = [k for k in I if k not in ("probe", "legal")]   # it is helping with somebody else's inquiry
    if lang == "eng" and re.search(r"\bincident (?:in|at|on|near|outside)\b", t) and not {"fine", "lawsuit"} & set(I): I = [k for k in I if k not in ("probe", "crime", "legal")]   # something that happened at a branch
    if "cartel" in I and "독점" in t and not re.search(r"담합|독과점|공정위|반독점|독점 ?(?:금지|지위|규제|혐의|소송|조사|논란|해소|폐해|남용|적 지위)", t): I.remove("cartel")   # the same Korean word means "exclusive": "the only supplier of appliances to a US builder"
    if re.match(r"\s*(?:에|에게|에 대한|에 대해)\s*갑질", after): return []   # somebody else bullied it
    if "cartel" in I and OKAY.search(t): I.remove("cartel")   # the competition office let a purchase through
    if CLAIM.search(after) or re.search(r"(?:заявлени\w+|иск\w{0,3}|жалоб\w+|lawsuit by|suit by|complaint by|demanda de|klage von|klage der|plainte de)\s+$", before): I = [k for k in I if k not in ("lawsuit", "insolvency", "fraud", "crime")]   # the company is the one bringing the case
    if first in CARS and STREETX.search(t) and "recall" not in I: I = [k for k in I if k in ("cartel", "bribery", "laundering", "greenwash", "tax", "insider", "strike")]
    if first in PLATFORM and re.match(r"\W*(?:pages?|accounts?|profiles?|posts?|groups?|ads?|live|videos?|messages?|marketplace|users?|friends?|hesab|sayfa|seite|konto|account|perfil|pagina|page|compte|страниц|аккаунт)\b", after) and "fine" not in I: return []
    if first == "michelin" and re.search(r"star|yildiz|etoil|stell|estrel|stern|guide|restaur", t) or first == "京东" and "京东方" in t: return []
    if "recall" in I and re.search(r"ponud|понуд|оферт|\boffer|\bbid\b|ambassad|посол|посла|embajador", t): I.remove("recall")
    if first in PLATFORM:   # what people do on a platform is not what the platform did
        if ONIT.search(before): I = [k for k in I if k == "fine" and re.search(r"\d", t)] if "fine" in I else []
        elif not hard: I = [k for k in I if k in ("breach", "strike", "recall", "cartel", "bribery", "forced", "greenwash", "tax", "insolvency")]
    elif ONIT.search(before) and re.search(r"(?:backed|owned) by\s*$", before): return []
    if "crime" in I and not set(I) & (CORE - {"strike", "recall", "harass"} | {"fine"}): I = [k for k in I if k not in ("crime", "probe")]   # an arrest alone: a robbery, a driver, a customer
    return idle(t, f, name, I, before, after) if I else I
STOP = set("the and for with that this from after over into have has was were are its his her will says said about more than been they their would could des les une pour dans avec par sur est qui que los las del una por con para como mas und der die das den dem von mit fur auf ist ein eine nach bei wegen della dei che per con una nel non piu alla dal com para uma dos das pela pelo bir icin ile daha nie jest dla przez oraz och att som till med det".split())
def marks(title, lang, name):   # what a headline says besides the company's name: words, numbers, or pairs of characters
    t = flat(nf(title, lang)).replace(name, " ")
    if lang in NOSPACE and nospace(t): c = "".join(ch for ch in t if ch.isalnum()); return {c[i:i + 2] for i in range(len(c) - 1)}
    return {w[:7] for w in re.findall(r"\w+", t) if (len(w) >= 4 or w.isdigit()) and w not in STOP}
def confirmed(A):
    """A: [(date, issues, language, headline, address, publisher, countries, name)] about one company. Keeps the articles that another publisher bears out within four days: the same story in the same
    language, or the same issue in another language with a number or a name in common. Returns them with how many other articles tell the same story."""
    A = sorted(A, key=lambda x: x[0]); M = [marks(x[3], x[2], x[7]) for x in A]; D = [int(x[0][:4]) * 372 + int(x[0][4:6]) * 31 + int(x[0][6:8]) for x in A]; n = [0] * len(A); own = [set() for _ in A]
    for i in range(len(A)):
        for j in range(i + 1, min(len(A), i + 400)):
            if D[j] - D[i] > 4: break
            if A[i][5] == A[j][5]: continue
            both = len(M[i] & M[j]); small = max(1, min(len(M[i]), len(M[j])))
            if A[i][2] == A[j][2]: same = both / small >= (0.3 if A[i][2] in NOSPACE else 0.34) and both >= (4 if A[i][2] in NOSPACE else 2)
            else: same = bool(set(A[i][1]) & set(A[j][1])) and (both >= 2 or both >= 1 and any(w.isdigit() and len(w) >= 3 or re.match(r"[a-z]{5}", w) for w in M[i] & M[j]))
            if same: n[i] += 1; n[j] += 1; own[i].add(A[j][5]); own[j].add(A[i][5])
    return [(*a, k) for a, k in zip(A, n) if k]

ORDER = ["workdeath", "forced", "laundering", "bribery", "greenwash", "cartel", "insider", "tax", "pollution", "breach", "recall", "insolvency", "fraud", "harass", "rights", "strike"]
def stories(A, gap=45):
    """Splits one company's confirmed articles into the separate matters they are about: an article joins a matter when it says the same things, or, in another language, when it raises the same issue in the
    same days. A matter ends after 45 quiet days. Returns [{"key", "a": [articles], "first", "last"}]."""
    import datetime; D = lambda s: datetime.date(int(s[:4]), int(s[4:6]), int(s[6:8])).toordinal(); C, live = [], []
    for a in sorted(A, key=lambda x: x[0]):
        core = [i for i in ORDER if i in a[1]]; key = core[0] if core else "legal"; m = marks(a[3], a[2], a[7]); d = D(a[0]); best = None
        live = [c for c in live if d - c["d1"] <= gap]
        for c in live:
            if key != "legal" and c["key"] != "legal" and c["key"] not in core: continue
            w = c["w"].get(a[2])
            if w:
                n = c["n"][a[2]]; ov = sum(1 for x in m if w[x] >= max(1, .12 * min(n, 60))); s = ov / max(3, min(len(m), 7))
                if ov < 2 or s < .3: continue
                s += .15 * (c["key"] == key)
            elif key != "legal" and c["key"] == key and d - c["d1"] <= 3: s = .2 + .01 * min(10, len(c["a"]))
            else: continue
            if best is None or s > best[0]: best = (s, c)
        if best: c = best[1]
        else: c = {"key": key, "a": [], "d1": d, "w": {}, "n": collections.Counter()}; C.append(c); live.append(c)
        if c["key"] == "legal" and key != "legal": c["key"] = key
        c["a"].append(a); c["d1"] = d; c["n"][a[2]] += 1; c["w"].setdefault(a[2], collections.Counter()).update(m)
    return C
