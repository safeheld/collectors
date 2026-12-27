"""The headline count only (companies and businesses, people), without reading the links: the same code as metrics.py up to the headline, so both always count alike. Prints counts only, writes nothing."""
import os
H = os.path.dirname(os.path.abspath(__file__)); s = open(H + "/metrics.py").read()
a = "pool.imap_unordered(links, [(b, i) for b in builds for i in range(NS)])"; b = 'cnt = np.zeros(len(nz), dtype=np.uint8)'
assert s.count(a) == 1 and s.count(b) == 1, "metrics.py has changed: bring this file into line"
s = s.replace(a, "[]").replace(b, 'print("counted", flush=True); store.ls("src/graph/none/"); raise SystemExit(0)')
exec(compile(s, H + "/metrics.py", "exec"), globals())   # in this module itself, so that the worker processes find the functions
