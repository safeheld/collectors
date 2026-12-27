"""What is in our own store, folder by folder: number of files, and whether the name of the folder stands in any builder. Finds data that was read and then never used. Prints our own folder names and counts only."""
import collections, glob, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "obliged_entities")); import store
C = collections.Counter()
for k, _ in store.ls("src/"):
    p = k.split("/")
    if p[1] == "graph": continue
    C["/".join(p[:3]) if len(p) > 3 else "/".join(p[:2])] += 1
    if len(p) > 4: C["/".join(p[:4])] += 1
code = {f: open(f).read() for d in ("graph", "chain", "obliged_entities", "registers") for f in glob.glob(os.path.join(H, "..", d, "*.py")) if "store_index" not in f}
for f, n in sorted(C.items()):
    leaf = f.split("/", 1)[1]; U = [os.path.basename(x) for x, s in code.items() if leaf + "/" in s or leaf + '"' in s or f"{leaf}." in s]; B = [u for u in U if u.startswith(("build", "resolve", "count", "serve"))]
    print("built " if B else "seen  " if U else "NOBODY", f, n, ",".join(B[:3]) or ",".join(U[:3]))
