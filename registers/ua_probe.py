"""FINTRAC MSB registry XLSX: print sheet names, header rows and value counts of status/services columns (structure only)."""
import io, urllib.request, collections, openpyxl
b = urllib.request.urlopen(urllib.request.Request("https://fintrac-canafe.canada.ca/msb-esm/reg-eng.xlsx", headers={"User-Agent": "Mozilla/5.0"}), timeout=600).read()
wb = openpyxl.load_workbook(io.BytesIO(b), read_only=True)
for ws in wb.worksheets:
    rows = ws.iter_rows(values_only=True)
    head = [next(rows, None) for _ in range(4)]
    print("ca sheet", ws.title, [h for h in head if h])
    n = 0
    for r in rows: n += 1
    print("ca rows", n)
