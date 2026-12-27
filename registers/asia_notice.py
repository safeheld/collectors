"""What Korean and Japanese company sites state about the company behind them. Korea: the E-Commerce Act (article 10) makes every shop show, on its front page, its name, representative and business registration number. Japan: companies show a company
profile (会社概要) with the registered name, the representative director, the head office and often the corporate number, and shops must name the person in charge (Act on Specified Commercial Transactions, article 11).
Companies only: a Korean number whose middle digits are 81 to 88 is a corporation's, the others are private people in business and are left out; a Japanese name must carry a company's legal form. Not kept: telephone, e-mail, street of a private person, anything else."""
import re, urllib.parse
from imprint_parse import text
KBRN = re.compile(r"사업자\s*(?:등록)?\s*(?:번호|no\.?)?\s*[:：\-|]?\s*\(?(\d{3})\s?-?\s?(\d{2})\s?-?\s?(\d{5})(?!\d)", re.I); KANY = re.compile(r"(?<!\d)(\d{3})-(8[1-8])-(\d{5})(?!\d)")
KREP = re.compile(r"(?:공동\s*대표(?:이사)?|각자\s*대표(?:이사)?|대표\s*이사|대표자\s*(?:명|성명)?|대표\s*(?:명)?|CEO)\s*[:：|]?\s*((?:[가-힣]{2,4})(?:\s*[,·/&ㆍ]\s*[가-힣]{2,4}){0,4})(?![가-힣])")
KNAME = re.compile(r"(?:상\s*호\s*(?:명)?|회\s*사\s*명|법\s*인\s*명|업\s*체\s*명|사업자\s*명)\s*(?:\([^)]{0,12}\))?\s*[:：|]\s*([^\n|/,]{2,40}?)(?=\s*(?:\n|\||/|,|대표|사업자|주소|$))"); KFORM = re.compile(r"((?:㈜|\(주\)|주식회사|유한회사|유한책임회사)\s*[가-힣A-Za-z0-9&.\-]{2,30}|[가-힣A-Za-z0-9&.\-]{2,30}\s*(?:㈜|\(주\)|주식회사|유한회사|유한책임회사))")
KNOT = set("번호 전화 이메일 주소 대표 문의 상담 메일 팩스 고객 센터 안내 소개 인사말 이사 이사회 번지 회사 개인 정보 관리 책임 책임자 담당 담당자 사업자 등록 통신 판매 호스팅 서비스 메뉴 로그인 회원 가입 브랜드 상품 제품 기업 연혁 오시는 오시는길 인사 말씀 약력 프로필 직통 콜센터 은행 계좌 이메일주소 전화번호 대표전화 대표번호 원장 원장님 병원 학교 교회".split())
SUR = "김이박최정강조윤장임한오서신권황안송류유전홍고문양손배백허남심노하곽성차주우구민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예경봉사부가복태목형두감음빈동온호범좌팽승간상시갈단견당화창"
def cks(b): d = [int(x) for x in b]; s = sum(a * w for a, w in zip(d, (1, 3, 7, 1, 3, 7, 1, 3, 5))) + d[8] * 5 // 10; return (10 - s % 10) % 10 == d[9]   # the check digit of a Korean business number
def korea(page):
    t = text(page); N = []
    for m in list(KBRN.finditer(t)) + list(KANY.finditer(t)):
        b = "".join(m.groups())
        if cks(b) and b not in [x[0] for x in N]: N.append((b, m.start()))
    C = [x for x in N if "81" <= x[0][3:5] <= "88"]
    if not C: return None if not N else {"solo": len(N)}
    if len(C) > 3: return {"many": len(C)}
    b, at = C[0]; w = t[max(0, at - 700):at + 500]; k = KNAME.search(w); f = KFORM.search(k[1]) if k else None; n = (k[1].strip() if k else None) or (lambda x: x and x[1])(KFORM.search(w)); P = []
    for m in KREP.finditer(w):
        for p in re.split(r"\s*[,·/&ㆍ]\s*", m[1]):
            if p not in KNOT and 2 <= len(p) <= 4 and p[0] in SUR and not any(p.startswith(x) and len(x) > 1 for x in ("전화", "이사", "주소", "번호", "문의", "상담", "고객")) and p not in P: P.append(p)
    return {"brn": b, "name": re.sub(r"\s+", " ", n)[:60] if n else None, "people": [(p, "Representative") for p in P[:4]]}
JLINK = re.compile(r"会社概要|企業概要|会社案内|企業情報|会社情報|会社紹介|企業案内|組織概要|法人概要|概要|company\s*(?:profile|info|outline|overview)|about\s*us|corporate", re.I); JBEST = re.compile(r"会社概要|企業概要|法人概要|company\s*(?:profile|outline|overview)", re.I)
JCO = r"(?:株式会社|有限会社|合同会社|合資会社|合名会社|一般社団法人|一般財団法人|医療法人|社会福祉法人|学校法人|協同組合)"; JNAME = re.compile(r"(?:会\s*社\s*名|商\s*号|社\s*名|法\s*人\s*名|名\s*称|称\s*号)\s*[:：\n|]?\s*([^\n]{2,60})"); JFULL = re.compile(rf"({JCO}[^\s\n、。,（(|/]{{1,30}}|[^\s\n、。,（(|/「」]{{1,30}}{JCO})")
JREP = re.compile(r"(代表取締役\s*(?:兼\s*)?(?:社長|会長|CEO|COO|執行役員|グループ)?\s*(?:兼\s*)?(?:社長|会長|CEO|COO|執行役員)*|取締役社長|代表社員|代表理事|理事長|代\s*表\s*者\s*(?:氏?名)?|代\s*表)\s*(?:[（(][^）)]{0,14}[）)])?\s*[:：\n|/／]?\s*(?:代表取締役\s*(?:兼\s*)?(?:社長|会長|CEO|COO|執行役員)*(?:\s*兼\s*(?:社長|会長|CEO|COO|執行役員)+)*|取締役社長|代表社員|代表理事|理事長|社長|会長|CEO|氏名)?\s*[:：\n|/／]?\s*([一-龥々ヶ]{1,4}[ \u3000]{0,3}[一-龥々ぁ-ん]{1,4}|[一-龥々ヶ]{1,4}[ \u3000]{1,3}[ァ-ヶー]{2,5})(?=$|[\s\n（(、,|/／・])", re.M)
JNUM = re.compile(r"法人番号\s*[:：\n|]?\s*(\d[\d\s\-‐]{11,18}\d)"); JADR = re.compile(r"((?:東京都|北海道|(?:京都|大阪)府|[一-龥]{2,3}県)[^\n]{2,50})")
JNOT = re.compile(r"取締|役員|挨拶|概要|会社|株式|社長|会長|代表|事業|所在|設立|資本|電話|本社|住所|沿革|名称|商号|理念|番号|組織|理事|監査|執行|部長|担当|責任|紹介|案内|情報|採用|製品|商品|方針|創業|創立|業務|内容|株主|銀行|取引|従業|社員|年月|営業|工場|支店|東京|大阪|京都|連絡|募集|略歴|経歴|氏名|昭和|平成|令和|者$|課$|部$|室$|様$|以下|他$|兼|資格|保有|メッセージ|日本|当社|弊社|経営|管理|技術|環境|安全|品質|感謝|検索|一覧|詳細|お|ご|を|は|が|に|で|と|も|から|まで|の[一-龥]{2}")
def jnum(s): d = [int(x) for x in s[1:]]; return (9 - sum(x * (1 if i % 2 == 0 else 2) for i, x in enumerate(reversed(d))) % 9) == int(s[0])   # the check digit of a Japanese corporate number
def japan(page):
    t = text(page); P = []
    for m in JREP.finditer(t):
        n = re.sub(r"[\s\u3000]+", " ", m[2]).strip()
        if JNOT.search(n) or len(n.replace(" ", "")) < 3 or len(n.replace(" ", "")) > 8: continue
        if n.replace(" ", "") not in [p[0].replace(" ", "") for p in P]: P.append((n, "Representative director" if "取締役" in m[0] else "Representative"))
    N = [k[1] for m in JNAME.finditer(t) for k in [JFULL.search(m[1])] if k][:3]   # the name beside "company name" first, then the names the page uses most
    for n, _ in __import__("collections").Counter(m[1] for m in JFULL.finditer(t)).most_common(8):
        if n not in N: N.append(n)
    N = [n for n in (re.sub(r"^(?:関連会社|グループ会社|発行者?|運営(?:会社)?|販売(?:元|業者)?|Copyright|©)[:：\s]*", "", n) for n in N) if not re.search(r"[<>\\]|&|\d{4}", n) and 5 <= len(n) <= 34]; x = JNUM.search(t); num = re.sub(r"\D", "", x[1]) if x else None
    A = list(dict.fromkeys(re.sub(r"[\s\u3000]+", "", a[1])[:24] for a in JADR.finditer(t) if re.search(r"[市区町村郡]", a[1][:18])))
    if not N or not (P or num): return None
    return {"names": N[:7], "num": num if num and len(num) == 13 and jnum(num) else None, "places": A[:6], "people": P[:4]}
