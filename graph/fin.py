"""One company's latest filed accounts as a graph link, with a plain financial standing worked out by fixed, published rules.
weak    stated going-concern doubt, accounts drawn up in liquidation, or liabilities above assets together with a loss or a short-term shortfall
watch   liabilities above assets; net assets halved in a year; sales down 30% or more; or a loss together with a short-term shortfall
strong  net assets positive and not falling, short-term assets at least 1.5 times short-term debts, and no loss reported
sound   none of the above, with a balance sheet on file
Small balance sheets (under 10,000 in the filing currency) are never graded on size alone."""
def link(b, r, src, url, day):
    c, p = r.get("cur") or {}, r.get("prev") or {}
    if not r.get("d") or not set(c) - {"employees"}: return None
    g = c.get; flags = []
    na, pna = g("net_assets"), p.get("net_assets"); eq = g("equity_ratio_pct")
    nca = g("net_current_assets"); ca, cl = g("current_assets"), g("creditors_within_one_year")
    if nca is None and ca is not None and cl is not None: nca = ca - abs(cl)
    ratio = ca / abs(cl) if ca is not None and cl else g("liquidity_ratio_pct") / 100 if g("liquidity_ratio_pct") is not None else None
    if ratio is None and nca is not None and ca and ca > nca: ratio = ca / (ca - nca)
    pr = next((g(k) for k in ("profit_after_tax", "profit_before_tax") if g(k) is not None), None)
    neg = na is not None and na < -1000 or na is None and eq is not None and eq < 0
    short = nca is not None and nca < -1000 or nca is None and ratio is not None and ratio < 0.8
    loss = pr is not None and pr < -1000
    if r.get("going_concern_doubt"): flags.append("The accounts state material uncertainty about continuing in business")
    if r.get("accounts_in_liquidation"): flags.append("Accounts drawn up in liquidation")
    if neg: flags.append("Liabilities exceed assets")
    if short: flags.append("Debts due within a year exceed short-term assets")
    if loss: flags.append("Loss for the year")
    half = na is not None and pna is not None and pna > 10000 and na < pna / 2
    if half and not neg: flags.append("Net assets more than halved in a year")
    t, pt = g("turnover"), p.get("turnover"); fall = t is not None and pt and pt > 10000 and t < 0.7 * pt
    if fall: flags.append("Sales down 30% or more in a year")
    if r.get("dormant"): st = "dormant"
    elif r.get("going_concern_doubt") or r.get("accounts_in_liquidation") or neg and (short or loss): st = "weak"
    elif neg or half or fall or loss and short: st = "watch"
    elif na is None and eq is None and ratio is None: st = "not_graded"
    elif (na or 0) > 10000 and (pna is None or na >= 0.95 * pna) and (ratio is None or ratio >= 1.5) and not loss and not short: st = "strong" if ratio is not None else "sound"
    elif na is None and eq is not None and eq >= 30 and (ratio or 0) >= 1.5 and not loss: st = "strong"
    else: st = "sound"
    return {"from": b, "to": b, "type": "accounts", "to_date": r["d"], "status": "filed", "currency": r.get("ccy") or "GBP", "figures": c, "previous": p or None, "standing": st, "flags": flags,
            **({"group_accounts": True} if r.get("group_accounts") else {}), "basis": "source_states", "ev": {"src": src, "url": url, "seen": day}}
def history(l, years):   # the earlier years of the same company onto its accounts link: newest first, one a year, fifteen at most; never the link's own year or a later one
    top = str((l or {}).get("to_date") or "")[:4]; seen, out = {top}, []
    if not l or not top.isdigit(): return l
    for y in sorted(years or [], key=lambda y: str(y.get("to_date") or ""), reverse=True):
        k = str(y.get("to_date") or "")[:4]
        if not k.isdigit() or k in seen or k > top or not y.get("figures"): continue
        seen.add(k); out.append({a: y[a] for a in ("to_date", "currency", "figures", "source", "group_accounts") if y.get(a)})
    return {**l, "history": out[:15]} if out else l
