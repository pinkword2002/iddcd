"""Paid-receipt cohort evidence and selective protection before changing course."""

def support230(row):
    return bool(row and (row["later_pair"] or row["peers"]>=2) and not row["mixed"])

def restricted230(cases,offers,scope,book,high,settings,peer):
    """Only narrow one of the reference's allowed sets. No new privilege."""
    weak=[]
    for site in offers:
        evidence=cases[site]
        mismatch=settings["filter"] and not (scope>>book[site][0])&1
        fragile=(evidence["mixed"] or evidence["persistent"][0]<.54
                 and not support230(evidence))
        alert=peer.get(site,0.)<-.015
        # Specialization is allowed to caution, never to write a fact.
        caution=evidence.get("delegate",False) and evidence["personal"]<.5
        if mismatch or caution or alert or (high and settings["guard"] and fragile):
            weak.append(site)
    if weak:
        return tuple(s for s in offers if s not in weak)
    if offers and high:
        return ()
    return offers
