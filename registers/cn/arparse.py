"""What a Chinese listed company's yearly report states on who runs it, who controls it, its ten largest holders and every company it owns. Tables are read by their ruled lines."""
import re,sys,subprocess,pymupdf as fitz
import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from cnparse import PER,CJ
fitz.TOOLS.mupdf_display_errors(False)
def c(s):   # spaces and line ends go inside Chinese text, one space stays between Latin words
    s=re.sub(r"\s+"," ",(s or "")).strip(); return re.sub(r"(?<=[^\x00-\x7f]) | (?=[^\x00-\x7f])","",s)
f0=lambda s: re.sub(r"\s+","",s or "")
def pct(s):
    m=re.fullmatch(r"(\d{1,3}(?:\.\d+)?)%?",f0(s)); return float(m[1]) if m and 0<float(m[1])<=100 else None
def tables(doc,pages):
    T=[]
    for p in pages:
        for t in doc[p].find_tables().tables:
            R=[[c(x) for x in r] for r in t.extract()]
            if R: T.append((p,t.bbox[1],R))
    return T
def section(tx,start,stop,most=14,first=0):
    a=next((i for i in range(first,len(tx)) if re.search(start,tx[i])),None)
    if a is None: return []
    out=[a]; m=re.search(start,tx[a])
    if re.search(stop,tx[a][m.end():]): return out
    for i in range(a+1,min(len(tx),a+most)):
        out.append(i)
        if re.search(stop,tx[i]): break
    return out
BODY=("委员会","国资委","财政局","财政厅","财政部","政府","办公室","联合会","协会","大学","管理局","研究院","科学院","中心","集团","公司","（有限合伙）","合伙企业","基金会","信托")
ORGN=re.compile(r"(?:公司|（有限合伙）|\(有限合伙\)|（普通合伙）|合伙企业|厂|中心|院|学校|研究所|集团|基金会|合作社|事务所|医院|幼儿园)$"); LAT=re.compile(r"(?i)\b(?:ltd|limited|inc|gmbh|b\.?v|n\.?v|llc|llp|corp|corporation|co|company|s\.?a|s\.?r\.?l|pte|sdn|bhd|kft|oy|ab|ag|pty|plc|s\.?p\.?a|sarl|sas|ltda|k\.?k|srl|a/?s|aps)\b\.?")
FIRST=lambda tx: max(30,len(tx)//2)
def find(path):
    """Which pages matter, and the words of the first pages: quick, no tables read."""
    raw=subprocess.run(["pdftotext",path,"-"],capture_output=True,text=True).stdout.split("\f")[:-1]; tx=[f0(x) for x in raw]
    lay=subprocess.run(["pdftotext","-layout","-l","18",path,"-"],capture_output=True,text=True).stdout
    S={"people":section(tx,r"(?:持股变动及(?:薪酬|报酬)情况|董事(?:、监事)?(?:和|、)高级管理人员(?:的)?(?:基本)?情况)",r"合计.{0,80}(?:其他情况说明|姓名主要工作经历|主要工作经历|任职情况)",9,first=20),
       "holders":section(tx,r"前(?:10|十)名股东(?:持股情况|（不含)|持股5%以上的股东或前10名股东持股情况",r"前(?:10|十)名无限售",4,first=20),
       "subs":section(tx,r"企业集团的构成",r"重要的非全资子公司",40,first=FIRST(tx)) or section(tx,r"在子公司中的权益",r"重要的非全资子公司|在合营",40,first=FIRST(tx))}
    ctrl=[i for i,x in enumerate(tx) if i>=20 and re.search(r"实际控制人(?:情况|及其一致行动人)",x) and re.search(r"实际控制人(?:姓名|名称|性质)|国籍|单位负责人|姓名|名称",x)][:4]
    S["ctrl"]=ctrl; P=sorted({*S["people"],*S["holders"],*S["subs"],*ctrl,*[i+1 for i in ctrl if i+1<len(tx)]}); at={p:k for k,p in enumerate(P)}
    return {"pages":len(tx),"lay":[l.strip() for l in lay.split("\n") if l.strip()],"P":P,"S":{k:[at[i] for i in v] for k,v in S.items()},"tx":{str(at[i]):tx[i] for i in {*ctrl,*[j+1 for j in ctrl if j+1<len(tx)]}},"next":{str(at[i]):at.get(i+1) for i in ctrl}}
def cut(path,P,to):
    d=fitz.open(path); n=fitz.open(); d.select(P) if P else None; d.save(to,garbage=4,deflate=True); d.close()
def read(path,g):
    """The facts, from the small file made by cut() and what find() said about it."""
    d=fitz.open(path); o={"pages":g["pages"]}; LL=g["lay"]
    for i,l in enumerate(LL):
        for k,w in (("name","公司的中文名称"),("en","公司的外文名称"),("head","公司的法定代表人")):
            if k in o or not l.startswith(w) or l.startswith("公司的外文名称缩写"): continue
            v=re.sub(r"^"+w+r"(?:（如有）|\(如有\))?\s*","",l)
            if k=="en" and v and i+1<len(LL) and re.match(r"^[A-Za-z&.,()\- ]+$",LL[i+1]) and not LL[i+1].startswith("公司"): v+=" "+LL[i+1]
            if k=="head": v=f0(v); v=v if PER.match(v) else None
            if k=="name": v=f0(v); v=v if v.endswith("公司") else None
            if v: o[k]=v
    AB={}   # the short names the report itself explains ("X means Y Co., Ltd.")
    for l in LL:
        m=re.match(r"^(.{2,60}?)\s+指\s+(.{4,90})$",l)
        if m and ORGN.search(f0(m[2])) :
            for a in re.split(r"[、，,/]",f0(m[1])): AB.setdefault(a.strip("“”\""),f0(m[2]))
    full=lambda n: (lambda k: AB.get(k,n) if AB.get(k) not in (None,"本公司") else n)(f0(n))
    P=g["S"]["people"]; D={}
    for p,y,R in tables(d,P):
        for r in R:
            r=[f0(x) for x in r]; n=next((i for i,x in enumerate(r[:3]) if PER.match(x)),None)
            if n is None or not any(x in("男","女") for x in r): continue
            t=next((x for x in r[n+1:n+5] if re.search(r"董事|监事|经理|总裁|总监|书记|秘书|财务|主席|负责人|工程师|技术",x)),"")
            D.setdefault(r[n],[]).append((t[:60],"离任" in r[:8]))
    o["people"]=[[n,max((x[0] for x in v),key=len),all(x[1] for x in v)] for n,v in D.items()]
    P=g["S"]["holders"]; H={}; KIND=r"^(?:境内|境外)?(?:自然人|非国有法人|国有法人|法人|其他)$|^国家$|^未知$|^境外|^国有"
    for p,y,R in tables(d,P):
        for r in R:
            w=[x for x in r if x and not re.fullmatch(r"[\d,.%\- ]+",x)]; kd=next((f0(x) for x in w[1:] if re.search(KIND,f0(x))),None)
            if len(r)>=5 and w and kd and len(w[0])>=2:
                v=next((float(m[1]) for x in r if (m:=re.fullmatch(r"(\d{1,2}\.\d{1,2})%?",f0(x)))),None)
                if v and w[0] not in H and len(H)<12: H[full(w[0])]=[v,kd[:12]]
    o["holders"]=H
    C=[]; o["controller_kind"]=None
    for i in g["S"]["ctrl"]:
        x=g["tx"][str(i)]; nx=g["next"][str(i)]
        no=[q.y0 for w in ("及实际控制人情况","存在实际控制人情况") for q in d[i].search_for(w)]; ys=[q.y0 for w in ("实际控制人情况","公司实际控制人及其一致行动人") for q in d[i].search_for(w) if not any(abs(q.y0-z)<4 for z in no)]
        if not ys: continue
        m=re.search(r"实际控制人性质[:：]?([^实]{2,20}?)实际控制人类型",x+(g["tx"].get(str(nx)) or "")); o["controller_kind"]=m[1] if m else o["controller_kind"]
        for p,y,R in tables(d,[i]+([nx] if nx is not None else [])):
            if p==i and y<min(ys): continue
            hd=False
            for r in R:
                r=[f0(z) for z in r]; s="".join(r); e=[z for z in r if z]
                if re.search(r"实际控制人(?:姓名|名称)",s): hd=True; continue
                if not e or re.search(r"主要职业|过去10|过去十|最终控制层面|股东名称|变更",s): hd=False; continue
                v=e[1] if e[0] in("姓名","名称") and len(e)==2 else e[0] if hd else None
                if v:
                    for z in re.split(r"[、，,；]",v):
                        if (PER.match(z) or z.endswith(BODY)) and z not in C: C.append(full(z))
            if C and p!=i: break
        if C: break
    o["controllers"]=C[:6]
    P=g["S"]["subs"]; S={}; col=None; stop=False
    for p,y,R in tables(d,P):
        if stop: break
        for r in R:
            s=f0("".join(r))
            if "少数股东" in s: stop=True; break
            k=next((i for i,z in enumerate(r) if "持股比例" in f0(z)),None)
            if k is not None or "子公司名称" in s: col=k if k is not None else col; continue
            if len(r)<5: continue
            n=next((z for z in r[:2] if z),""); n=full(re.sub(r"^(?:[（(]?\d{1,3}[)）]?[、.．]|\d{1,3}(?=[^\d\x00-\x7f]))","",n).strip()); lo=max(2,(col or 3)-1); v=[pct(z) for z in r[lo:] if pct(z) and ("%" in z or not re.fullmatch(r"0?\d",z.strip()) or float(z)>0)][:2]
            if v and (ORGN.search(f0(n)) or LAT.search(n) or r[0]=="" and False) and n not in S: S[n]=[round(sum(v),4) if sum(v)<=100.01 else max(v),next((z for z in r[1:5] if re.search(rf"^[{CJ}]{{2,12}}$",z)),None)]
    o["subs"]=S; d.close(); return o
def parse(path):
    g=find(path); cut(path,g["P"],"/tmp/_cut.pdf"); return read("/tmp/_cut.pdf",g)
if __name__=="__main__":
    import time
    for f in sys.argv[1:]:
        t=time.time(); o=parse(f); print(f,round(time.time()-t,1),"s",{k:(v if not isinstance(v,(dict,list)) else len(v)) for k,v in o.items()}); print("  holders",list(o["holders"].items())[:3]); print("  controllers",o["controllers"]); print("  subs",list(o["subs"].items())[:4])
