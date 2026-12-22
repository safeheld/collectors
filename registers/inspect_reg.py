import urllib.request, re, io, zipfile, collections
def get(u, h={}): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", **h}), timeout=120)
for p in ("en_monthlyaccountsdata.html", "en_accountsdata.html"):
    t = get("https://download.companieshouse.gov.uk/" + p).read().decode("utf-8", "ignore")
    l = re.findall(r'href="([^"]+\.zip)"[^>]*>([^<]*)</a>\s*([^<]*)', t); print("PAGE", p, len(l)); [print("  Z", x) for x in l[:16]]
    if "daily" not in p and p == "en_accountsdata.html" and l:
        b = get("https://download.companieshouse.gov.uk/" + l[0][0]).read(); z = zipfile.ZipFile(io.BytesIO(b)); n = z.namelist(); print("files", len(n), n[:3], collections.Counter(x.rsplit(".", 1)[-1] for x in n))
        tags = collections.Counter(); 
        for x in n[:1500]:
            s = z.read(x).decode("utf-8", "ignore"); tags.update(set(re.findall(r'<ix:nonFraction[^>]*\bname="[^":]*:([A-Za-z]+)"', s)))
        print("tags", tags.most_common(45)); s = z.read(n[5]).decode("utf-8", "ignore"); print("ctx", re.findall(r"<xbrli:context.*?</xbrli:context>", s, re.S)[:2]); print("fact", re.findall(r"<ix:nonFraction[^>]*>[^<]*<", s)[:4])
