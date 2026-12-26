"""Shared by the supplier-link builds: which names are plainly an organisation's (in the languages of the publishers), totals per pair, and reading large files straight from the network. Everything else comes from readkit.py."""
import re, struct, subprocess, zlib
from readkit import *
# words that show a name is an organisation, not a private person (the house list in build_contracts.py, plus Spanish, Portuguese, Italian, French and German forms)
ORG = re.compile(r"\b(LLC|INC|CORP|CORPORATION|CO|COMPANY|LTD|LTDA|LIMITED|LIMITADA|LP|LLP|PLC|GMBH|AG|KG|BV|NV|SA|SAS|SAC|SAA|SRL|SARL|SPA|SNC|SCRL|EIRL|EIRELI|CIA|COMPANIA|SOCIEDAD|SOCIEDADE|SOCIETA|SOCIETE|ASOCIACION|ASSOCIACAO|ASSOCIAZIONE|ASSOCIATION|"
                 r"COOPERATIVA|COOPERATIVE|FUNDACION|FUNDACAO|FONDAZIONE|FOUNDATION|CONSORCIO|CONSORZIO|CONSORTIUM|EMPRESA|EMPRESAS|IMPORTADORA|EXPORTADORA|DISTRIBUIDORA|COMERCIAL|COMERCIALIZADORA|COMERCIO|CONSTRUCTORA|CONSTRUTORA|INDUSTRIA|INDUSTRIAS|INDUSTRIES|"
                 r"SERVICIOS|SERVICOS|SERVIZI|SERVICES|GROUP|GRUPO|GRUPPO|HOLDING|HOLDINGS|BANK|BANCO|BANCA|UNIVERSITY|UNIVERSIDAD|UNIVERSIDADE|UNIVERSITA|INSTITUTE|INSTITUTO|ISTITUTO|HOSPITAL|CLINICA|LABORATORIO|LABORATORIOS|LABORATORIES|FARMACIA|PHARMA|"
                 r"INTERNATIONAL|INTERNACIONAL|TECHNOLOGIES|TECHNOLOGY|TECNOLOGIA|SOLUTIONS|SOLUCIONES|SYSTEMS|SISTEMAS|ENGINEERING|INGENIERIA|ENGENHARIA|LOGISTICS|LOGISTICA|TRADING|ENTERPRISES|PARTNERS|MUNICIPALIDAD|MUNICIPIO|MINISTERIO|MINISTRY|"
                 r"AUTHORITY|AGENCY|COUNCIL|TRUST|FUND|ENERGY|ENERGIA|ELECTRIC|MINING|MINERA|PETROLEUM|OIL|GAS|SHIPPING|AIRLINES|AIRWAYS|AVIATION|MOTORS|STEEL|CHEMICAL|CHEMICALS|TEXTILES|FOODS|AB|AS|ASA|OY|OYJ|APS|SP|ZOO|DOO|OOO|TOV|JSC|PJSC|LLP|PTY|PTE|BHD|PT|CV|TBK)\b")
def is_org(name):   # "S.R.L." and "S. R. L." read as "SRL"
    t = " ".join(norm(name)); return bool(ORG.search(t) or ORG.search(re.sub(r"\b(?:[A-Z] )+[A-Z]\b", lambda m: m[0].replace(" ", ""), t)))
def fetch(url, out=None, t=600, rng=None):
    """One polite fetch with curl; returns bytes, or writes to a file when out is given."""
    a = ["curl", "-sSL", "--fail", "-m", str(t), "-A", UA] + (["-r", rng] if rng else []) + (["-o", out] if out else []) + [url]
    r = subprocess.run(a, capture_output=True)
    if r.returncode and not (rng and r.returncode == 18): raise SystemExit(f"could not read {url}: {r.stderr.decode()[:200]}")
    return r.stdout
def gz_lines(url, max_mb=None, t=3600):
    """Reads a gzip file line by line straight from the network: nothing is kept on disk."""
    a = ["curl", "-sSL", "--fail", "-m", str(t), "-A", UA] + (["-r", f"0-{int(max_mb * 1048576)}"] if max_mb else []) + [url]
    p = subprocess.Popen(a, stdout=subprocess.PIPE); d = zlib.decompressobj(31); tail = b""
    while True:
        b = p.stdout.read(1 << 20)
        if not b: break
        while b:   # one file can be several gzip pieces, one after another
            tail += d.decompress(b); b = d.unused_data
            if d.eof: d = zlib.decompressobj(31)
        parts = tail.split(b"\n"); tail = parts.pop()
        for x in parts:
            if x: yield x
    if tail.strip() and not max_mb: yield tail
    p.wait()
    if p.returncode and not max_mb: raise SystemExit(f'the file broke off ({p.returncode}), nothing written: {url[:140]}')
def add(d, k, v, n, a, b):
    """Totals per pair: value, count, first date, last date (the house 'add')."""
    o = d.get(k)
    if o is None: d[k] = [v, n, a, b]
    else: o[0] += v; o[1] += n; o[2] = min(o[2] or a, a or o[2]) if (o[2] or a) else None; o[3] = max(o[3] or b, b or o[3]) if (o[3] or b) else None
def num(x):
    try: v = float(x); return v if 0 <= v < 1e13 else 0.0
    except (TypeError, ValueError): return 0.0
def remote_zip_members(url):
    """Lists the members of a zip file on the network without fetching it: (name, offset of its header, packed size, full size)."""
    import struct
    h = subprocess.run(["curl", "-sSLI", "-m", "60", "-A", UA, url], capture_output=True).stdout.decode("latin-1")
    size = int([l.split(":")[1] for l in h.splitlines() if l.lower().startswith("content-length")][-1])
    tail = fetch(url, rng=f"{max(0, size - 200000)}-{size - 1}"); i = tail.rfind(b"PK\x05\x06"); cd_size, cd_off = struct.unpack("<II", tail[i + 12:i + 20])
    j = tail.rfind(b"PK\x06\x06")
    if cd_off == 0xFFFFFFFF and j >= 0: cd_size, cd_off = struct.unpack("<QQ", tail[j + 40:j + 56])
    cd = tail[len(tail) - (size - cd_off):][:cd_size] if size - cd_off <= len(tail) else fetch(url, rng=f"{cd_off}-{cd_off + cd_size - 1}")
    out, p = [], 0
    while cd[p:p + 4] == b"PK\x01\x02":
        csize, usize, nl, el, cl = struct.unpack("<IIHHH", cd[p + 20:p + 34]); off = struct.unpack("<I", cd[p + 42:p + 46])[0]; name = cd[p + 46:p + 46 + nl].decode("utf-8", "replace"); ex = cd[p + 46 + nl:p + 46 + nl + el]; q = 0
        while q + 4 <= len(ex):
            tag, ln = struct.unpack("<HH", ex[q:q + 4])
            if tag == 1:
                v = ex[q + 4:q + 4 + ln]; k = 0
                if usize == 0xFFFFFFFF: usize = struct.unpack("<Q", v[k:k + 8])[0]; k += 8
                if csize == 0xFFFFFFFF: csize = struct.unpack("<Q", v[k:k + 8])[0]; k += 8
                if off == 0xFFFFFFFF: off = struct.unpack("<Q", v[k:k + 8])[0]
            q += 4 + ln
        out.append((name, off, csize, usize)); p += 46 + nl + el + cl
    return out
def remote_zip_lines(url, member, t=3600):
    """Reads one member of a zip file on the network line by line; only that member's bytes are fetched and nothing is kept on disk."""
    import struct
    name, off, csize, usize = member; head = fetch(url, rng=f"{off}-{off + 29}"); nl, el = struct.unpack("<HH", head[26:30]); start = off + 30 + nl + el
    p = subprocess.Popen(["curl", "-sSL", "--fail", "-m", str(t), "-A", UA, "-r", f"{start}-{start + csize - 1}", url], stdout=subprocess.PIPE); d = zlib.decompressobj(-15); tail = b""
    while True:
        b = p.stdout.read(1 << 20)
        if not b: break
        tail += d.decompress(b); parts = tail.split(b"\n"); tail = parts.pop()
        for x in parts: yield x
    if tail: yield tail
    p.wait()
    if p.returncode: raise SystemExit(f'the file broke off ({p.returncode}), nothing written: {url[:140]}')
