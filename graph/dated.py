"""Facts that a source states for one day and that may have changed since: never to be shown as today's. The service counts only "ended" and "historic" as past, and shows an owner with `said` and `from_date` under "What was published on that day, not a record of who owns the company today".
If the service learns to print the day beside a status of its own, change WORD here and nothing else."""
WORD = "historic"
MONTH = "January February March April May June July August September October November December".split()
def long(day): y, m, d = day.split("-"); return f"{int(d)} {MONTH[int(m) - 1]} {y}"
def owner(day, holder, company, pct, source, of="the shares"):   # the fields an ownership link needs
    company = company.rstrip(".")
    return {"status": WORD, "from_date": day, "said": f"{source} states that on {long(day)} {holder} held {f'{pct:.8f}'.rstrip('0').rstrip('.')}% of {of} of {company}." if pct else f"{source} states that on {long(day)} {holder} controlled {company}."}
