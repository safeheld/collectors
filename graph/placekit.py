"""Words and small helpers shared by the two readers of the open map of places."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
LEX = re.compile(r"REALT|REAL ESTATE|ESTATES?\b|PROPERT|HOMES?\b|IMMO|INMO|IMOB|IMOV|INMUEB|FINCAS|MAKELAAR|VASTGOED|M(A|AE)GLER|EIENDOM|FASTIGHET|NIERUCHOM|REALITN|NEKRETNIN|INGATLAN|EMLAK|GAYRIMENKUL|\bLAW\b|LEGAL|ABOGAD|ADVOGAD|AVOCAT|AVVOCAT|ADVOKAT|ADVOCA|KANZLEI|KANCELAR|HUKUK|NOTAR|\bTAX|FISCAL|STEUER|ACCOUNT|COMPTA|CONTAB|COMMERCIALIST|BOOKKEEP|BOEKHOUD|KSIEGOW|UCETN|MUHASEB|"
                 r"BANK|BANQUE|BANCO|BANCA|SPARKASSE|CREDIT|KREDIT|CAJA|FINAN|LOAN|MORTGAGE|HYPOTHE|INSUR|ASSUR|SEGURO|ASSICURA|VERSICHER|SIGORTA|POJIST|UBEZPIECZ|VERZEKER|EXCHANGE|CAMBIO|MONEY|WESTERN UNION|REMIT|GALLER|GALER|ANTIQ|ANTIK|\bART\b|KUNST|AUCTION|INVEST|CAPITAL|WEALTH|ADVIS|CONSULT|PARTNER|OFFICE|STUDIO|BUREAU|BURO|OFICINA|AGENC|AGENZIA|AGENTUR|\d")
FAR = re.compile(r"公司|事務所|事务所|不動産|不动产|房产|房產|地产|地產|银行|銀行|金庫|会計|會計|会计|税理|法律|保険|保险|保險|証券|证券|부동산|공인중개사|은행|법률|법무|회계|세무|보험|عقار|بنك|مصرف|محام|تأمين|صراف|недвиж|банк|агент|юрид|адвокат|нотар|страх|บริษัท|ธนาคาร|สำนักงาน|נדל|בנק|ביטוח|משרד|τραπεζ|ακινητ|μεσιτ|ασφαλ|λογιστ", re.I)
key = lambda n: " ".join(norm(n)) if len(re.findall(r"[A-Za-z]", n)) >= 3 else re.sub(r"\W+", "", n.casefold())
tidy = lambda x: clean(re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", x or "")).strip(" `'\"*•|-_.,;:~") 
