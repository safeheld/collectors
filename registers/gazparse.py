import re,sys,collections
E1=re.compile(r"((?:[A-Z]{2}|\d\d)\d{6}|[A-Z]\d{7}|[A-Z]{2}\d{5}[A-Z])\s+(?:\(([A-L]\d*)\)\s+)?(\d\d/\d\d/\d{4})")
def pages(t):
    head=None
    for p in t.split("\f"):
        L=p.split("\n"); c=collections.Counter()
        for l in L:
            m=list(E1.finditer(l))
            if len(m)==2:
                a=m[0].end(); s=a+len(l[a:])-len(l[a:].lstrip()); c[s]+=1
        col=c.most_common(1)[0][0] if c else None
        yield L,col
def cells(L,col):   # two columns, one after the other
    if col is None: return [L]
    return [[l[:col-1] if len(l)>=col else l for l in L],[l[col:] if len(l)>col else "" for l in L]]
def rows(t):
    sec=None
    for L,col in pages(t):
        for l in L[:8]:
            m=re.match(r"\s*\((A\d)\)\s*CERTIFICATE OF INCORPORATION",l)
            if m: sec=m.group(1)
        if any(re.search(r"\([B-L]\d\)\s+\d\d/\d\d/\d{4}",l) for l in L): sec=None
        for C in cells(L,col):
            cur=None
            for l in C:
                m=E1.search(l)
                if m:
                    if cur: yield cur
                    cur=[" ".join(l[:m.start()].split()),m.group(1),m.group(2) or sec,m.group(3)]
                elif cur and l.startswith(" ") and l.strip() and not l.startswith("      "): cur[0]+=" "+" ".join(l.split())
                elif l.strip(): 
                    if cur: yield cur
                    cur=None
            if cur: yield cur
if __name__=="__main__":
    t=open(sys.argv[1],errors="ignore").read(); st=collections.Counter(); N={}; tot=len(E1.findall(t))
    for n,k,d,dt in rows(t): st[d]+=1; N.setdefault(k,collections.Counter())[n]+=1
    print("entries by pattern",tot,"parsed",sum(st.values()),"companies",len(N)); print(st.most_common(30)); print("prefix",collections.Counter(k[:2] if not k[:2].isdigit() else "0-9" for k in N).most_common(12))
    print("companies written two ways",sum(len(v)>1 for v in N.values()),"empty names",sum("" in v for v in N.values()))
    import random; random.seed(1)
    for k in random.sample(sorted(k for k,v in N.items() if len(v)>1),12): print(k,dict(N[k]))
