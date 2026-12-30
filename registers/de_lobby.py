"""Germany's register of organisations that speak to parliament and government (Lobbyregistergesetz; https://www.lobbyregister.bundestag.de). By law each organisation states there its name, address and the persons who may act for it, and files its yearly accounts,
which for a group name every company it owns. Read from the public entry pages the register's own site map lists (robots.txt leaves them open and closes the search files, which are not used), one request every 1.5 seconds.
Kept: name, legal form, town, website, day of the last change, names and functions of the persons who may act for it, and the group's list of companies. Not kept: telephone, e-mail, lobbyists, clients, donations.
Output src/annual/lobby/<part>.jl.gz. Goes on where it stopped; an entry is read again when 60 days old. Prints counts only. Usage: de_lobby.py | de_lobby.py test R000005 ..."""
import collections, gzip, html, json, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")]
import annual_fetch as F; H = "https://www.lobbyregister.bundestag.de"; st = collections.Counter(); T0 = time.time()
clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x or ""))).strip()
def entry(u):
    t = F.raw(u, 3_000_000, 60).decode("utf-8", "replace"); i = t.find('id="mod-common-content"'); x = clean(re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t)); m = re.search(r"Seiteninhalt (.{2,300}?) Registernummer: (R\d{6})", x)
    if not m: return None
    head = [clean(y) for y in re.findall(r"(?s)<h[1-3][^>]*>(.*?)</h[1-3]>", t)]; name = next((y for y in head if y and m[1].startswith(y)), None); form = m[1][len(name):].strip(" ,") if name else None
    r = {"id": m[2], "name": name or m[1], "form": form, "url": u, "read": time.strftime("%Y-%m-%d")}
    for k, w in (("changed", r"Letzte Änderung: (\d\d\.\d\d\.\d{4})"), ("post", r"Adresse: .{3,160}? (\d{5} [A-ZÄÖÜ][^\d]{2,40}?) Deutschland"), ("web", r"Webseiten: (\S+)")):
        m = re.search(w, x); r[k] = m[1] if m else None
    b = re.search(r"(?s)Vertretungsberechtigte Person\(en\)(.*?)(?:<h\d|Betraute Personen)", t); P = []
    for q in re.findall(r'(?s)mod-common-search-person-name">(.*?)</strong>\s*(.*?)(?=mod-common-search-person-name|$)', b[1] if b else ""): q = (q[0], re.sub(r"<[^>]*$", "", q[1])); f = re.search(r"Funktion:?\s*(.{2,120}?)(?: Telefonnummer| E-Mail| Kontakt|$)", clean(q[1])); P.append([clean(q[0]), f[1] if f else None])
    r["people"] = P[:40]; a = re.search(r'(?s)id="annualReport".*?(?=<h[23][\s>]|$)', t); y = re.search(r"Geschäftsjahr: (\d\d/\d\d) bis (\d\d)/(\d\d)", clean("<" + a[0])) if a else None
    r["end"] = f"20{y[3]}-{y[2]}" if y else None; r["pdf"] = list(dict.fromkeys(re.findall(r'href="([^"]+\.pdf)"', a[0])))[:3] if a else []
    for p in r["pdf"]:
        p = p if p.startswith("http") else H + p; time.sleep(1.5); why, N, L = F.report(p); st["accounts: " + (why or "read")] += 1
        if L and len(L) > len(r.get("rows") or []): r["rows"], r["names"], r["report"] = L, N, p
    return r
if __name__ == "__main__":
    if sys.argv[1:2] == ["test"]:
        for k in sys.argv[2:]: r = entry(f"{H}/suche/{k}"); R = r.pop("rows", []); print(json.dumps(r, ensure_ascii=False)[:900]); print("   rows", len(R), R[:2]); time.sleep(1.5)
        raise SystemExit
    import store; K = "src/annual/lobby/00.jl.gz"; out = {}
    for l in gzip.decompress(store.get(K) or gzip.compress(b"")).decode().split("\n"):
        if l: r = json.loads(l); out[r["id"]] = r
    U = sorted(set(re.findall(r"<loc>(" + H + r"/suche/R\d{6})</loc>", F.raw(H + "/sitemaps/registereintraege.xml", 5_000_000, 60).decode()))); old = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 60 * 86400)); todo = [u for u in U if (out.get(u[-7:]) or {}).get("read", "") < old]; print("entries", len(U), "held", len(out), "to read", len(todo), flush=True)
    if len(U) < 4000: raise SystemExit("too few entries")
    keep = lambda: store.put(K, gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in out.values()).encode())); bad = 0
    for n, u in enumerate(todo):
        try: r = entry(u); bad = 0
        except F.urllib.error.HTTPError as e:
            st[f"answer {e.code}"] += 1; bad += 1; r = None
            if e.code in (401, 403, 429) or bad > 20: print("the site says stop", e.code, flush=True); break
        except Exception as e: st[type(e).__name__] += 1; r = None
        if r and r["form"] == "Natürliche Person": out[r["id"]] = {"id": r["id"], "read": r["read"], "person": 1}; st["private persons, left out"] += 1; r = None
        if r: out[r["id"]] = r; st["entries"] += 1; st["with a list of companies"] += bool(r.get("rows")); st["companies listed"] += len(r.get("rows") or []); st["with people"] += bool(r["people"])
        time.sleep(1.5)
        if n % 200 == 199: keep(); print(n + 1, dict(st), int(time.time() - T0), "s", flush=True)
        if time.time() - T0 > 19500: break
    keep(); print("stored", len(out), dict(st), flush=True)
