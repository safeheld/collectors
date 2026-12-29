"""Directors, secretaries and LLP members of every British company, from the whole file of Companies House (product 195 or 216, "Company Appointments Snapshot"), turned into the
same lines registers/uk_officers.py keeps, with the company's name and standing at the end, for graph/build_ukofficers.py. The file opens for the first seven days of each month.
Never kept: addresses, postcodes, the day of birth. Prints counts only.
Usage: uk_officers_file.py <file.dat or .zip> [...] | uk_officers_file.py test <file.dat>"""
import collections, gzip, io, json, os, re, sys, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities"))
TEST = sys.argv[1:2] == ["test"]; FILES = sys.argv[2:] if TEST else sys.argv[1:]; ROOT = "src/ch-officers/raw"; st = collections.Counter()
ROLE = {"00": "secretary", "01": "director", "02": "secretary", "03": "director", "04": "llp-member", "05": "llp-designated-member", "11": "judicial-factor", "12": "receiver-and-manager", "13": "cic-manager",
        "17": "member-of-a-management-organ", "18": "member-of-a-supervisory-organ", "19": "member-of-an-administrative-organ"}
REC = re.compile(rb"^[A-Z0-9 ]{8}[12]"); day = lambda x: f"{x[:4]}-{x[4:6]}-{x[6:8]}" if re.fullmatch(r"(1[89]|20)\d{6}", x) else None
nice = lambda s: re.sub(r"(^|[\s'\-(/])([^\W\d_])", lambda m: m.group(1) + m.group(2).upper(), s.lower()) if s.isupper() else s   # the file prints in capitals
STAND = {b"D": "dissolved", b"C": "converted or closed", b"L": "in liquidation", b"R": "in receivership"}   # how the file marks a company; blank = active
nice_co = lambda s: re.sub(r"\s+", " ", s.split("<")[0]).strip()
def text(b):
    try: return b.decode("utf-8")
    except UnicodeDecodeError: return b.decode("cp1252", "replace")
def records(f):   # one record a line; a few hold a line break inside a field and are put together again by their stated length
    cur = b""
    for raw in f:
        line = raw.rstrip(b"\r\n")
        if cur:
            at = 76 if cur[8:9] == b"2" else 40; want = at + int(cur[at - 4:at]) if cur[at - 4:at].isdigit() else 0
            if len(cur) < want and not REC.match(line) and not line.startswith(b"99999999"): cur += b" " + line; st["records put together again"] += 1; continue
            yield cur
        cur = line
    if cur: yield cur
def read(f, put):
    n = 0; num = None; rows = []; head = None; end = None
    for b in records(f):
        if head is None:
            if b[:8] != b"DDDDSNAP": raise SystemExit("not an appointments snapshot: nothing kept")
            head = day(b[12:20].decode("ascii", "replace")); 
            if not head: raise SystemExit("the file carries no date: nothing kept")
            continue
        if b[:8] == b"99999999": end = int(b[8:16]); break
        n += 1; t = b[8:9]
        if t == b"1":
            if num: put(num, head, rows, who, stat)
            num, rows = b[:8].decode("ascii", "replace").strip().upper(), []; who = nice_co(text(b[40:])); stat = STAND.get(b[9:10], "active"); st["companies"] += 1; st["companies " + stat] += 1; continue
        if t != b"2" or not num or b[:8].decode("ascii", "replace").strip().upper() != num: st["lines not understood"] += 1; continue
        x = b[:76].decode("ascii", "replace"); v = [re.sub(r"\s+", " ", y).strip() for y in text(b[76:]).split("<")] + [""] * 14; title, fore, sur, honours = v[:4]; occ, nat, res = (nice(y) for y in v[11:14]); fore = nice(fore)
        corp = x[24] == "Y"; role = ROLE.get(x[10:12]); st["people" if not corp else "companies as officers"] += 1
        if not role: role = "officer"; st["role not in the published list"] += 1
        name = " ".join(y for y in (fore, sur) if y) if corp else ", ".join([sur, fore] + ([title.capitalize() if title.isupper() else title] if title else []))
        birth = f"{x[56:60]}-{x[60:62]}" if re.fullmatch(r"(1[89]|20)\d\d(0[1-9]|1[0-2])", x[56:62]) else None; st["with month of birth"] += bool(birth)
        if not (sur or fore): st["no name"] += 1; continue
        rows.append([name, ("corporate-" if corp else "") + role, day(x[32:40]), day(x[40:48]), birth, nat or None, res or None, occ or None, x[12:24].strip() or None, None, None])
    if num: put(num, head, rows, who, stat)
    if end is None: raise SystemExit("the file stops before its last line: not whole, nothing more kept")
    if end != n: raise SystemExit(f"the file states {end} records, {n} read: nothing more kept")
    if st["lines not understood"] > n * .001: raise SystemExit("too many lines not understood: look at the format first")
def opened(p):
    if p.lower().endswith(".zip"):
        z = zipfile.ZipFile(p)
        for m in sorted(z.namelist()):
            if m.lower().endswith((".dat", ".txt")): yield m, io.BufferedReader(z.open(m), 1 << 20)
    else: yield os.path.basename(p), open(p, "rb")
if __name__ == "__main__":
    if not FILES: raise SystemExit(__doc__)
    if not TEST: import store
    for p in FILES:
        for name, f in opened(p):
            out, part, kept = [], [0], []
            def save(d):
                if out and not TEST: k = f"{ROOT}/{d}-file-{re.sub(r'[^A-Za-z0-9]', '', name)[-16:]}-{part[0]:03d}.jl.gz"; kept.append((k, gzip.compress("\n".join(out).encode(), 6)))
                elif out: kept.append(("test", list(out)))
                part[0] += 1; out.clear()
            last = [None]
            def put(num, d, rows, who, stat):
                last[0] = d; out.append(json.dumps([num, d, rows, who, stat], ensure_ascii=False, separators=(",", ":")))
                if len(out) >= 100000: save(d)
            read(f, put); save(last[0])
            if TEST: print(*(x for _, L in kept for x in L[:3]), sep="\n")
            else:
                for k, b in kept: store.put(k, b)   # only a file read whole to its last line is kept
            print(name, dict(st), flush=True)
