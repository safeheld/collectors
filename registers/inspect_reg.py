"""Prints field names (not values) of the first records of each stored register file."""
import os, sys, io, gzip, json, zipfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys})[-1]
def shape(o, d=0):
    if isinstance(o, dict): return {k: shape(v, d + 1) for k, v in list(o.items())[:40]} if d < 3 else "{...}"
    if isinstance(o, list): return [shape(o[0], d + 1)] if o else []
    return type(o).__name__
names = sorted({k.split("/", 3)[3].rsplit(".part", 1)[0] for k in keys if k.split("/")[2] == day})
for n in names:
    first = store.get(f"src/reg/{day}/{n}.part00")
    try:
        if n.endswith(".gz"):
            t = gzip.GzipFile(fileobj=io.BytesIO(first)).read(400000).decode("utf-8", "ignore")
            i = t.find("{", 1); j = t.find("\n  }, {") if "\n  }, {" in t else t.find("},{")
            print(n, "head:", t[:30].replace("\n", " "))
            obj = json.loads(t[i:j + 4].rstrip(", {").rstrip(",")) if j > 0 else None
            print(n, json.dumps(shape(obj))[:1500] if obj else "no parse")
        elif n.endswith(".zip"):
            z = zipfile.ZipFile(io.BytesIO(first)); m = z.namelist()[0]; raw = z.open(m).read(300000).decode("utf-8", "ignore")
            if n.endswith(".csv.zip"): print(n, m, "header:", raw.splitlines()[0][:600])
            else:
                i = raw.find("{"); depth = 0
                for k, ch in enumerate(raw[i:], i):
                    depth += (ch == "{") - (ch == "}")
                    if depth == 0: break
                print(n, m, json.dumps(shape(json.loads(raw[i:k + 1])))[:1500])
    except Exception as e: print(n, "inspect error", type(e).__name__, str(e)[:120])
