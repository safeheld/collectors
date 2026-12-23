"""The headline of one article, without the paper's own name; from the address when the page gives none."""
import re, urllib.parse
def headline(a):
    if a.get("title"): a["title"] = re.sub(r"\((?:NASDAQ|NYSE|LSE|TSX|ASX|OTC\w*|NSE|BSE)[^)]*\)", " ", a["title"], flags=re.I)   # a stock code is not a mention of the exchange
    if a.get("title"):   # drop the paper's own name at the end: "... | The Straits Times"
        h = re.split(r"\s[|\u2013\u2014-]\s", a["title"]); keep = " - ".join(h[:-1]) if len(h) > 1 and len(h[-1].split()) <= 6 else a["title"]
        return keep if len(keep.split()) >= 4 else a["title"]
    parts = [x for x in urllib.parse.unquote(urllib.parse.urlparse(a["url"]).path).split("/") if x]
    s = max(parts, key=len) if parts else ""
    return re.sub(r"[-_.+]+", " ", re.sub(r"\.\w{2,5}$|\b[0-9a-f]{8,}\b|\d{4,}", " ", s)).strip()
_h = headline
def headline(a):
    h = _h(a)   # Chinese and Japanese pages put the site part after _ or ｜
    c = re.split(r"[_｜|]| - |--", h)[0].strip(" -") if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", h) else h
    return c if len(c) >= 8 else h
