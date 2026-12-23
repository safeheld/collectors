"""News risk signals from the GDELT 2.0 Global Knowledge Graph (worldwide news monitored every 15 minutes, many languages
machine-translated). Keeps articles carrying financial-crime or ESG risk themes, with the organisations they name, the
countries they mention, tone and source URL. Output: src/news/<day>.jl.gz. Prints counts only."""
import csv, html, io, json, gzip, os, re, sys, time, zipfile, datetime, urllib.request, collections
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
csv.field_size_limit(10**8)
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u, t=300):
    for a in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
        except Exception as e:
            if a == 3 or getattr(e, "code", 0) == 404: raise
            time.sleep(10 * (a + 1))
# risk themes, grouped into the categories clients see
THEMES = {
  "financial_crime": ("CORRUPTION", "MONEY_LAUNDERING", "FRAUD", "TAX_EVASION", "BRIBERY", "EMBEZZLEMENT", "WB_2076_FINANCIAL_CRIME", "ECON_BANKRUPTCY", "EPU_POLICY_SANCTIONS", "SANCTIONS", "ORGANIZED_CRIME", "CYBER_ATTACK", "SCAM"),
  "environment": ("POLLUTION", "OIL_SPILL", "ENV_DEFORESTATION", "WATER_SECURITY", "TOXIC", "UNGP_CLIMATE"),
  "labour_and_human_rights": ("FORCED_LABOR", "CHILD_LABOR", "HUMAN_TRAFFICKING", "SLAVERY", "LABOR_STRIKE", "UNGP_FORCED_LABOUR", "WORKPLACE_DEATH", "HUMAN_RIGHTS_ABUSES", "UNREST_", "STRIKE", "UNGP_CRIME_VIOLENCE", "UNGP_CHILD"),
  "governance_and_legal": ("ARREST", "LEGISLATION_FINES", "CRIME_ILLEGAL", "LAWSUIT", "PROSECUTION", "INVESTIGATION", "SEIZE", "RESIGNATION"),
}
def cats(themes):
    out = set()
    for t in themes:
        for c, keys in THEMES.items():
            if any(t.startswith(k) or k in t for k in keys): out.add(c)
    return out
# FEED=x reads the other GDELT feed: articles in 65 other languages, themes and names worked out from GDELT's own machine translation, headline kept as published
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "graph")); from news_lang import issues; from build_news_title import headline
X = os.environ.get("FEED") == "x"; DEST = "src/news_x" if X else "src/news"
day = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else (datetime.datetime.utcnow() - datetime.timedelta(days=1)).strftime("%Y%m%d")
if os.environ.get("SKIP") and any(k.endswith(f"/{day}.jl.gz") for k, _ in store.ls(f"{DEST}/{day}")): print("already held", DEST, day); sys.exit()
urls = [f"http://data.gdeltproject.org/gdeltv2/{day}{h:02d}{m:02d}00{'.translation' if X else ''}.gkg.csv.zip" for h in range(24) for m in (0, 15, 30, 45)]
print("gkg files", day, len(urls), flush=True)
out, st, LG = [], collections.Counter(), collections.Counter()
for u in urls:
    try: z = zipfile.ZipFile(io.BytesIO(get(u)))
    except Exception: st["file_errors"] += 1; continue
    for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8", errors="ignore"), delimiter="\t"):
        if len(r) < 16: continue
        st["articles"] += 1
        themes = [t.split(",")[0] for t in (r[8] or r[7]).split(";") if t]
        c = cats(themes)
        if not c: continue
        orgs = sorted({o.split(",")[0].strip() for o in (r[14] or r[13]).split(";") if o.strip()})
        if not orgs: continue
        locs = sorted({x.split("#")[2] for x in (r[10] or r[9]).split(";") if x.count("#") >= 3 and len(x.split("#")[2]) == 2})
        tone = (r[15] or "").split(",")[0]
        ti = re.search(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", r[26], re.S) if len(r) > 26 else None
        title = html.unescape(ti.group(1)).strip()[:300] if ti else None
        st["with_title"] += bool(title)
        lg = re.search(r"srclc:(\w+)", r[25]) if X and len(r) > 25 else None
        if day < "20250101" and not issues(headline({"title": title, "url": r[4]}), lg.group(1) if lg else "eng"): continue   # older years: only headlines that accuse somebody of something are kept
        lang = re.search(r"srclc:(\w+)", r[25]) if X and len(r) > 25 else None
        out.append(json.dumps({**({"lang": lang.group(1) if lang else None} if X else {}), "date": r[1][:8], "url": r[4], "title": title, "source": r[3], "categories": sorted(c), "themes": sorted({t for t in themes if cats([t])})[:20],
                               "orgs": orgs[:30], "countries_fips": locs[:20], "tone": float(tone) if re.fullmatch(r"-?\d+(\.\d+)?", tone or "") else None}, ensure_ascii=False))
        st["risk_articles"] += 1
        if X: LG[lang.group(1) if lang else "?"] += 1
if st["file_errors"] > 60: print("::warning::most files missing", day, st["file_errors"])
if out: store.put(f"{DEST}/{day}.jl.gz", gzip.compress(("\n".join(out) + "\n").encode()))
print("news", DEST, day, dict(st), "MB", round(sum(map(len, out)) / 1e6), LG.most_common(30), flush=True)
