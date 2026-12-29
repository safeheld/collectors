"""Saves rows in the licence register's own format, for collectors that read one register each."""
import csv, gzip, io, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
COLS = ["key", "register", "name", "country", "state", "licence_type", "reference", "status", "address", "source_url", "detail"]
def save(name, rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    store.put(f"src/lic/extra/{name}.csv.gz", gzip.compress(buf.getvalue().encode())); print(name, "rows", len(rows), flush=True)
