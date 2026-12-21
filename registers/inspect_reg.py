# Probe public register pages: status, type, size and any export links (no personal data printed)
import urllib.request, re, ssl
U = ["https://eservices.mas.gov.sg/fid/institution?sector=Payments",
     "https://eservices.mas.gov.sg/fid/institution?sector=Payments&category=Major%20Payment%20Institution",
     "https://eservices.mas.gov.sg/fid/institution/export?sector=Payments",
     "https://online.austrac.gov.au/ao/public/rsregister.xhtml",
     "https://www.austrac.gov.au/business/how-comply-guidance-and-resources/digital-currency-exchange-providers/digital-currency-exchange-register",
     "https://www.fsa.go.jp/en/regulated/licensed/index.html",
     "https://www.fsa.go.jp/menkyo/menkyoj/kasoutuka.xlsx"]
for u in U:
    try:
        rq = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        b = urllib.request.urlopen(rq, timeout=60).read()
        links = set(re.findall(rb'href="([^"]+?(?:export|xls|xlsx|csv|download|Download|Export)[^"]*)"', b))
        print("OK", u, len(b), b[:200].replace(b"\n", b" ")[:120])
        for l in list(links)[:25]: print("   link", l.decode(errors="replace")[:200])
    except Exception as e:
        print("ERR", u, repr(e)[:200])
