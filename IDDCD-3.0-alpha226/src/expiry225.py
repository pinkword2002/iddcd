"""Episode-specific memory protection. Only settled personal intakes enter the book."""


class Quarantine225:
    """A quarantined version is (site, reported purpose, completed receipt step).

    Reusing a previously affected site does not implicate its new version.
    Counters never act as evidence. The service ledger remains untouched.
    """
    def __init__(self):
        self.watch = {}   # (site, purpose, seen) -> (first, expiry, source, old, new)
        self.counts = {}
        self.last = ()

    def _count(self, name, n=1):
        self.counts[name] = self.counts.get(name, 0) + n

    def observe(self, t, book, event=None):
        self.last = ()
        if not self.watch and event is None:
            return
        changes = []
        verified = set()
        for key, info in tuple(self.watch.items()):
            site, role, last = key
            rec = book.get(site)
            reason = None
            if rec is None or rec[0] != role or rec[2]+1 != last:
                if event is not None and event[0] == site:
                    if event[2] == role:
                        verified.add((role,info[0]))
                        reason = "confirmed"
                    else:
                        reason = "replaced"
                else:
                    reason = "removed"
            elif t >= info[1]:
                reason = "timeout"
            if reason:
                del self.watch[key]
                changes.append((key,reason))
                self._count(reason)
        if verified:
            for k, v in tuple(self.watch.items()):
                if (k[1],v[0]) in verified and v[1] > t+6:
                    self.watch[k] = (v[0],t+6,*v[2:])
                    changes.append((k,"shorten"))
                    self._count("shorten")
        if event is not None:
            site, old, new = event
            if old is not None and old != new:
                self._count("conflicts")
                for s, (purpose, _, stamp, _) in book.items():
                    if stamp+1 >= t or purpose not in (old,new):
                        continue
                    k = (s,purpose,stamp+1)
                    if k not in self.watch:
                        self.watch[k] = (t,t+24,site,old,new)
                        changes.append((k,"conflict"))
                        self._count("added")
                    else:
                        v = self.watch[k]
                        due = min(v[0]+36,t+24)
                        if due > v[1]:
                            self.watch[k] = (v[0],due,*v[2:])
                            changes.append((k,"repeat"))
                            self._count("extended")
        self.last = tuple(changes)

    def snapshot(self, t, book, lens=()):
        return {k:v for k,v in self.watch.items() if k[0] not in lens and k[0] in book
                and (book[k[0]][0],book[k[0]][2]+1)==k[1:] and k[2]<v[0]<=t<v[1]}

    def held(self, t, book, lens, fixed=None):
        """A fixed intervention never extends an old version's original end."""
        if not self.watch:
            return ()
        return tuple(k[0] for k,v in self.snapshot(t,book,lens).items()
                     if fixed is None or (k in fixed and t<fixed[k][1] and fixed[k][0]==v[0]))
