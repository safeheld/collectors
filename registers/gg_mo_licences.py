"""Licensed firms of Guernsey and Macao, in the licence register's own row format, to src/lic/extra/gg_gfsc.csv.gz and mo_amcm.csv.gz.
Guernsey Financial Services Commission: wrote on 30 December 2026 that it has no objection to its public list being reproduced, the Commission named as the source with a link to its page; it changes more often than weekly, so it is read every day.
Monetary Authority of Macao: wrote on 30 December 2026 that its list of authorised institutions is on its website. Both lists are read from the address the public page itself takes them from. Private persons holding a licence of their own are left out. Counts only are printed."""
import collections, html, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from weblib_rows import save
WHO = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
def get(u, **h):
    time.sleep(1.5); return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": WHO, **h}), timeout=90).read())
text = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x or ""))).strip()
def guernsey():
    P = "https://www.gfsc.gg/commission/regulated-entities"; rows, st = [], collections.Counter()
    for r in get("https://www.gfsc.gg/gfsc-company/feed/regulated")["companies"]:
        name, lic, flt, ref = text(r["name"]).rstrip("* ").strip(), text(r["Licences"]), text(r["Filters"]), text(r["GFSC_x0020_Ref"])
        if not name or not lic or not ref: st["left out, incomplete"] += 1; continue
        if re.search(r"\bPersonal\b", lic): st["left out, a private person"] += 1; continue
        parts = [x.strip() for x in flt.split(",") if x.strip()]; over = [bool(re.search(r"Surrender|Revoked", x)) for x in parts]
        if not parts: st["left out, standing not stated"] += 1; continue
        gone = all(over)   # the "Filters" field is the one that agrees with the entry's own page; "Status" and "surrendered" do not always (30 December 2026)
        if any(over) and not gone: st["part ended"] += 1; lic = ", ".join(x for x, o in zip(parts, over) if not o)   # only what is still in force is named
        rows.append({"key": f"GG-GFSC:{ref}:{lic[:60]}" + (":ended" if gone else ""), "register": "Guernsey Financial Services Commission regulated entities", "name": name, "country": "GG", "state": "", "licence_type": f"{lic} (Guernsey Financial Services Commission)",
                     "reference": ref, "status": "Surrendered, revoked or suspended" if gone else "Licensed", "address": "", "source_url": f"{P}/{ref}", "detail": json.dumps({"as_listed": flt})}); st["ended" if gone else "in force"] += 1
    print("Guernsey", dict(st), flush=True)
    if st["in force"] < 2000: sys.exit("Guernsey: too few rows, the held copy stays")
    save("gg_gfsc", rows)
def macao():
    A, P = "https://www.amcm.gov.mo/api/v1.0/cms/", "https://www.amcm.gov.mo/en/"; rows, st = [], collections.Counter()
    for g in get(A + "company_cats", **{"Api-Language": "en"})["data"]:
        for c in g["children"]:
            E = get(A + "companies?slug=" + c["slug"], **{"Api-Language": "en"}).get("data") or {}; Z = get(A + "companies?slug=" + c["slug"], **{"Api-Language": "zh_TW"}).get("data") or {}
            zh = {x["position"]: text(x["company"]) for x in Z.get("companies") or []}
            for x in E.get("companies") or []:
                n = text(x["company"]); 
                if not n: continue
                w = str(x.get("website") or ""); d = {k: v for k, v in {"name_local": zh.get(x["position"]) if zh.get(x["position"]) != n else None, "website": w if w.startswith("http") else None, "list_date": str(E.get("updatedAt") or "")[:10]}.items() if v}
                rows.append({"key": f"MO-AMCM:{c['slug']}:{n[:80]}", "register": "Monetary Authority of Macao authorised institutions", "name": n, "country": "MO", "state": "", "licence_type": f"{text(c['title'])} (Monetary Authority of Macao)", "reference": "", "status": "Authorised", "address": text(x.get("address")), "source_url": P, "detail": json.dumps(d, ensure_ascii=False)}); st[text(c["title"])] += 1
    print("Macao", len(rows), dict(st), flush=True)
    if len(rows) < 60: sys.exit("Macao: too few rows, the held copy stays")
    save("mo_amcm", rows)
if __name__ == "__main__":
    for f in (guernsey, macao):
        try: f()
        except SystemExit as e: print(e, flush=True); os.environ["BAD"] = "1"
    if os.environ.get("BAD"): sys.exit(1)
