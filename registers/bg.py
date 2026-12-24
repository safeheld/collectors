"""Bulgaria, the Commercial Register and Register of Non-Profit Legal Entities (Registry Agency, portal.registryagency.bg). Open to everybody free of charge by law (Commercial Register Act, article 11).
One company at a time by its number (EIK), today or as it stood on any day since 2008: partners with their share, sole owner, real owners (since 2019), managers, boards, pledges over shares.
Personal numbers are not on the register. Reads politely: one question at a time, a pause between, and stops when the register stops answering.
  python3 bg.py one EIK [day]        prints what is read
  python3 bg.py list FILE OUT        reads the numbers in FILE (one a line, or "EIK day"), adds one JSON line each to OUT; can be stopped and run again"""
import datetime, html, json, os, re, subprocess, sys, time
B, UA, GAP = "https://portal.registryagency.bg/CR/api/Deeds/", "Buckingham-Intelligence/1.0 (hello@safeheld.com)", float(os.environ.get("GAP", "0.35"))
def get(eik, day=None):
    u = f"{B}{eik}?loadFieldsFromAllLegalForms=false" + (f"&entryDate={day}T00:00:00.000Z" if day else "")
    for t in range(6):
        r = subprocess.run(["curl", "-sS", "--max-time", "45", "-A", UA, "-H", "accept: application/json", "-w", "\n%{http_code}", u], capture_output=True, text=True); time.sleep(GAP)
        b, _, c = r.stdout.rpartition("\n")
        if c in ("200", "204"): return json.loads(b) if b.strip().startswith("{") else None
        if c in ("403", "429"): time.sleep(30 * (t + 1)); continue
        time.sleep(3 * (t + 1))
    raise SystemExit("the register does not answer; stopped")
text = lambda h: re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<br\s*/?>", "\n", h or "")))).strip()
COUNTRY = re.compile(r"Държава:\s*([А-ЯA-Z][^,\n]*)"); NUM = re.compile(r"(?:ЕИК(?:/ПИК)?|Идентификация|ПИК)[:\s]*([0-9A-Z][0-9A-Z\- ./]{3,20})"); AMT = re.compile(r"(?:Размер на (?:дяловото участие|дела)|Дял|Вноска)[^0-9]{0,12}([\d .]+(?:,\d+)?)\s*(лв|евро|EUR|BGN|€)?", re.I); PCT = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s*(?:%|на сто|процент)")
ROLES = {"7": "Manager", "7a": "Manager", "8": "Manager of the branch", "10": "Representative", "11": "How it is represented", "12": "Board of directors", "13": "Management board", "14": "Supervisory board", "15": "Control board", "16": "Manager of a limited partnership", "17": "Procurator", "18": "Sole trader", "19": "Partner", "20": "Partner with unlimited liability", "21": "Limited partner", "23": "Sole owner", "23a": "Shareholder", "25": "Pledge over a share", "26": "Attachment of a share", "550": "Real owner", "49": "Representative of the liquidator", "501": "End of liquidation", "502": "Liquidator"}
OWN, OFF = ("18", "19", "20", "21", "23", "550"), ("7", "7a", "8", "10", "12", "13", "14", "15", "16", "17", "502")
def people(f, k):
    out = []
    for blk in re.findall(r"<div class='record-container[^']*'>(.*?)</div>", f["htmlData"], re.S):
        t = text(blk)
        if not t or re.match(r"(Начин|Мандат|Дата|Срок|Други|Заличено)", t): continue
        first = re.split(r",\s*(?:ЕИК|Държава|Размер|Идентификация|дата|чуждестранно|ПИК)|\n", t)[0].strip(" ,"); parts = first.split(","); n = parts[0].strip(); m = NUM.search(t); num = m[1].strip(" .,") if m else (parts[1].strip() if len(parts) > 1 and re.search(r"\d{4}", parts[1]) else None); a = AMT.search(t); c = COUNTRY.search(t); p = PCT.search(t)
        if len(n) < 3: continue
        out.append({k_: v for k_, v in {"n": n, "id": num, "c": c[1].strip() if c else None, "a": float(re.sub(r"\s", "", a[1]).replace(",", ".").rstrip(".") or 0) if a else None, "p": float(p[1].replace(",", ".")) if p and k == "550" else None, "d": (f.get("fieldEntryDate") or "")[:10] or None, "t": t[:400] if k == "550" else None}.items() if v not in (None, "")})
    return out
def parse(J):
    r = {"b": J.get("uic"), "n": J.get("companyName"), "st": J.get("deedStatus"), "lf": J.get("legalForm"), "own": [], "off": []}
    for s in J.get("sections") or []:
        for d in s.get("subDeeds") or []:
            if d.get("subUICType") not in (None, 1) and s.get("nameCode") != "CR_GL_GENERAL_STATUS_L" and "BENEFICIAL" not in str(s.get("nameCode")): pass
            for g in d.get("groups") or []:
                for f in g.get("fields") or []:
                    k = re.sub(r"^CR_F_|_L$", "", f.get("nameCode") or ""); h = f.get("htmlData") or ""
                    if not h: continue
                    if k == "2": r["n"] = text(h) or r["n"]
                    elif k == "3": r["form"] = text(h)
                    elif k == "4": r["e"] = text(h)
                    elif k == "5": r["adr"] = " ".join(text(h).split())[:240]
                    elif k == "31": r["cap"] = text(h)[:60]
                    elif k == "1": r["d0"] = (f.get("fieldEntryDate") or "")[:10]
                    elif k == "27": r["ended"] = (f.get("fieldEntryDate") or "")[:10]
                    elif k in OWN: r["own"] += [{**x, "as": ROLES[k]} for x in people(f, k)]
                    elif k in OFF: r["off"] += [{**x, "as": ROLES[k]} for x in people(f, k)]
                    elif k in ("25", "26"): r.setdefault("pledge", []).append({"d": (f.get("fieldEntryDate") or "")[:10], "k": ROLES[k], "t": " ".join(text(h).split())[:300]})
    return {k: v for k, v in r.items() if v not in (None, "", [])}
def read(eik, day=None):
    J = get(eik, day)
    if not J or not J.get("uic"): return {"b": eik, "none": 1, **({"day": day} if day else {})}
    r = parse(J)
    if not day and not r.get("own") and r.get("ended"):   # struck off: as it stood the day before
        d = (datetime.date.fromisoformat(r["ended"]) - datetime.timedelta(1)).isoformat(); q = get(eik, d)
        if q and q.get("uic"): r = {**parse(q), "ended": r["ended"], "st": r.get("st"), "as_of": d}
    if day: r["day"] = day
    return r
if __name__ == "__main__":
    if sys.argv[1] == "one": print(json.dumps(read(*sys.argv[2:4]), ensure_ascii=False, indent=1))
    else:
        done = {(x["b"], x.get("day")) for x in map(json.loads, open(sys.argv[3]))} if os.path.exists(sys.argv[3]) else set(); n = 0
        with open(sys.argv[3], "a") as o:
            for l in open(sys.argv[2]):
                w = l.split()
                if not w or (w[0], w[1] if len(w) > 1 else None) in done: continue
                o.write(json.dumps(read(*w[:2]), ensure_ascii=False) + "\n"); o.flush(); n += 1
                if n % 100 == 0: print("read", n, flush=True)
        print("read", n)
