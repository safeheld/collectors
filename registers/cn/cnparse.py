"""Facts a Chinese listed company states about its subsidiaries and partners in an official filing: name, credit code, head of the company (legal representative), start date, capital, town, and who holds what share."""
import re
CJ="\u4e00-\u9fa5"; ORG=rf"[{CJ}（）()A-Za-z0-9·&\-]{{2,60}}?(?:有限责任公司|股份有限公司|集团有限公司|有限公司|股份公司|集团公司|公司|（有限合伙）|\(有限合伙\)|（普通合伙）|合伙企业)"
USC=re.compile(r"(?<![0-9A-Z])(9[1-3][0-9]{6}[0-9A-HJ-NPQRTUWXY]{10})(?![0-9A-Z])"); W=dict(zip("0123456789ABCDEFGHJKLMNPQRTUWXY",range(31)))
def usc_ok(c):
    s=sum(W[x]*pow(3,i,31) for i,x in enumerate(c[:17]))%31; return W[c[17]]==(31-s)%31
SUR="王李张刘陈杨黄赵吴周徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾肖田董袁潘于蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤温康施文牛樊葛邢安齐易乔伍庞颜倪庄聂章鲁岳翟殷詹申欧耿关兰焦俞左柳甘祝包宁尚符舒阮柯纪梅童凌毕单季裴霍涂成苗谷盛曲翁冉骆蓝路游辛靳管柴蒙鲍华喻祁蒲房滕屈饶解牟艾尤阳时穆农司卓古吉缪简车项连芦麦褚娄窦戚岑景党宫费卜冷晏席卫米柏宗瞿桂全佟应臧闵苟邬边卞姬师和仇栾隋商刁沙荣巫寇桑郎甄丛仲虞敖巩明佘池查麻苑迟邝官封谈匡鞠惠荆乐冀郁胥南班储原栗燕楚鄢劳谌奚皮粟冼蔺楼盘满闻位厉伊仝区郜海阚花权强帅屠豆朴盖练廉禹井祖漆巴丰支卿国狄平计索宣晋相初门云容敬来扈晁芮都普阙浦戈伏鹿薄邸雍辜羊阿乌母裘亓修邰赫杭况那宿鲜印逯隆茹诺战慕危玉银亢嵇公哈湛宾戎勾茅利於呼居揭干但尉冶斯元束檀衣信展阴昝智幸奉植衡富尧闭由欧阳司马上官诸葛东方皇甫尉迟公孙慕容令狐长孙"
PER=re.compile(rf"^[{SUR}][{CJ}·]{{1,3}}$")
LAB=r"(?:被担保人名称|被担保方名称|被担保人姓名|公司名称|企业名称|单位名称|被担保公司名称|担保对象|被担保人|被担保方|债务人名称|公司全称|名\s*称|中文名称)"
BAD=re.compile(r"类型|上市公司|请注明|以下|股东|主要|经营|业务|生产|销售|构成|关系|情况|名称|及其|比例|担保|本公司|该公司|等.{0,3}公司$|子公司|孙公司|^(?:有限|股份|集团)?公司$|^\\d")
def good(n): return len(n)>=6 and not BAD.search(n) and n.count("公司")<=2 and bool(re.search(rf"[{CJ}]{{4}}",n))
def clean(s): return re.sub(r"\s+","",s)
def date(s):
    m=re.search(r"((?:19|20)\d\d)\s*[年\-/.]\s*(\d{1,2})\s*[月\-/.]\s*(\d{1,2})",s); return f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}" if m else None
def town(s):
    s=clean(s); m=re.match(rf"(?:中国)?((?:[{CJ}]{{2,7}}?(?:省|自治区))?(?:[{CJ}]{{2,8}}?(?:市|自治州|地区|盟))|(?:北京|上海|天津|重庆)市?)",s); return m[1] if m else None
def head(L,i):   # the name beside the words "legal representative"
    m=re.search(r"法\s*定\s*代\s*表\s*人\s*(?:或负责人|（负责人）|\(负责人\)|/负责人|姓名)?\s*[:：]?\s*(.*)$",L[i]); v=m[1].strip() if m else ""
    v=re.split(r"[；;，,。、]|\s{2,}|注册资本|成立",v)[0]; v=clean(v); return v if PER.match(v) and not re.search(r"代表|授权|公司|签字|签署|办理|身份|先生$|女士$",v) else None
def name_near(L,i,lo,hi):
    for j in list(range(i,lo-1,-1))+list(range(i+1,hi)):
        m=re.search(LAB+rf"\s*[:：]?\s*({ORG})(?=$|[（(，,。；;\s])",L[j])
        if m and not re.search(r"^(?:本|该|上述)?公司$",clean(m[1])): return clean(m[1]),j
    for j in range(i-1,lo-1,-1):   # a numbered heading that is the company's name
        m=re.match(rf"^(?:[（(][一二三四五六七八九十\d]{{1,3}}[)）]\s*|[一二三四五六七八九十]{{1,3}}\s*[、.．]\s*|\d{{1,3}}\s*[)）、.．]?\s*){{1,3}}({ORG})\s*(?:[（(].{{0,60}})?[:：]?$",L[j])
        if m: return clean(m[1]),j
    return None,None
SH1=re.compile(rf"({ORG}|自然人[{CJ}·]{{2,4}})\s*(?:直接|间接|合计)?(?:持股比例为?|持股|持有(?:其|该公司|其股权|股权|(?!公司)[\u4e00-\u9fa5（）()A-Za-z]{{2,24}}?)?|出资比例为?|出资占比|占比|占)\s*(?:的)?\s*(\d{{1,3}}(?:\.\d+)?)\s*%")
OWN=re.compile(r"(?<![限份团）)子孙该母])(?:本公司|公司|上市公司)\s*(?:直接|合计)?持有\s*(?:其|该公司|标的公司|[^，。；]{2,16}?)?\s*(\d{1,3}(?:\.\d+)?)\s*%\s*(?:的)?\s*(?:股权|股份|表决权|出资|权益)|本公司持股\s*(\d{1,3}(?:\.\d+)?)\s*%|(?<![限份团）)子孙该母])公司持股(?:比例)?(?:为)?[:：]?\s*(\d{1,3}(?:\.\d+)?)\s*%|本公司持有其\s*(\d{1,3}(?:\.\d+)?)\s*%")
def listed(t):
    m=re.findall(rf"([{CJ}（）()A-Za-z0-9]{{4,30}}?股份(?:有限)?公司)\s*董\s*事\s*会",t); m=[clean(x) for x in m if not re.match(r"^(?:本|该)",clean(x))]
    if m: return max(set(m),key=m.count)
    m=re.findall(rf"^\s*([{CJ}（）()A-Za-z0-9]{{4,30}}?股份有限公司)\s*$",t,re.M); return clean(m[0]) if m else None
def parse(t,short=None):
    short=re.sub(r"\s|^\*?ST","",short or ""); SHORT=re.compile(rf"(?:{re.escape(short)})\s*(?:直接|合计)?(?:持有[\u4e00-\u9fa5（）()A-Za-z]{{0,24}}?|持股比例为?|持股)\s*(\d{{1,3}}(?:\.\d+)?)\s*%") if len(short)>2 else None
    L=[l.strip() for l in t.split("\n") if l.strip()]; A=[i for i,l in enumerate(L) if re.search(r"法\s*定\s*代\s*表\s*人",l) and head(L,i)]; out=[]
    for k,i in enumerate(A):
        lo=max(0,i-16,(A[k-1]+1) if k else 0); hi=min(len(L),i+40,A[k+1] if k+1<len(A) else len(L)); n,j=name_near(L,i,lo,min(hi,i+8))
        if not n or not good(n): continue
        if j<i: lo=j
        else:
            hi2=hi
        # the block ends where the next company's own lines begin
        for q in range(i+1,hi):
            if re.search(LAB+r"\s*[:：]",L[q]) and q!=j or re.match(rf"^(?:[（(][一二三四五六七八九十\d]{{1,3}}[)）]\s*|[一二三四五六七八九十]{{1,3}}\s*[、.．]\s*|\d{{1,3}}\s*[)）、.．]?\s*){{1,3}}{ORG}\s*(?:[（(].{{0,60}})?$",L[q]): hi=q; break
        B=L[lo:hi]; J="".join(clean(x) for x in B); o={"name":n,"head":head(L,i)}
        U=[u for u in USC.findall("\n".join(B)) if usc_ok(u)]
        if len(set(U))==1: o["code"]=U[0]
        for l in B:
            if "date" not in o and re.search(r"成\s*立|设\s*立\s*日|注册日期",l) and date(l): o["date"]=date(l)
            if "town" not in o:
                m=re.search(r"(?:注册地址|注册地点|注册地|住\s*所|注册住所|公司地址|地\s*址)\s*[:：]?\s*(.+)",l)
                if m and town(m[1]): o["town"]=town(m[1])
            if "cap" not in o:
                m=re.search(r"注册资本\s*(?:（[^）]*）|\([^)]*\))?\s*[:：]?\s*(?:人民币|为)?\s*([\d,，.]+)\s*(万|亿)?\s*(?:人民币|元)?\s*(人民币|元|美元|港元|港币|欧元)?",l)
                if m and m[2]:
                    try: o["cap"]=round(float(re.sub(r"[,，]","",m[1]))*(1e4 if m[2]=="万" else 1e8)); o["ccy"]={"美元":"USD","港元":"HKD","港币":"HKD","欧元":"EUR"}.get(m[3] or ("美元" if "美元" in l else "港" if "港" in l else ""),"CNY")
                    except ValueError: pass
        H={}
        for w,p in SH1.findall(J):
            w=re.sub(r"^(?:其中|股东|由|及|和|与|主要股东及持股比例|股权结构|例)[:：]?","",w); w2=re.sub(r"^自然人","",w)
            if w2 in ("公司","本公司","上市公司") : H["@"]=float(p)
            elif w!=w2 and PER.match(w2): H["人"+w2]=float(p)
            elif w2.endswith("公司") and len(w2)<5: continue
            elif w==w2 and w2!=n and good(w2): H[w2]=float(p)
        if SHORT and "@" not in H and (m:=SHORT.search(J)): H["@"]=float(m[1])
        m=OWN.search(J)
        if m and "@" not in H: H["@"]=float(next(x for x in m.groups() if x))
        if not H and re.search(r"(?:系|为|是)?(?:本公司|公司|上市公司)(?:之|的|合并报表范围内的?)?全资(?:子|孙)?公司|关系[:：]?全资子公司"+(rf"|为{re.escape(short)}(?:的|之)?全资(?:子|孙)?公司" if len(short)>2 else ""),J): H["@"]=100.0; o["whole"]=True
        o["holders"]={a:b for a,b in H.items() if 0<b<=100}
        if sum(o["holders"].values())>100.6: o["holders"]={k:v for k,v in o["holders"].items() if k=="@"}
        out.append(o)
    return out
