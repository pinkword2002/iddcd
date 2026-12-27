"""从同一张随机表生成单文件、无网络、无持久存储的本地实验页面。"""
from __future__ import annotations
import json
from pathlib import Path
import zipfile
from plan131 import FIELDS, PROBES, REST_MS, ROLES, STEP_MS, plan

BASE = (zipfile.Path(__loader__.archive) if getattr(__loader__, "archive", None)
        else Path(__file__).resolve().parent)
OPEN = '<script type="application/json" id="payload">'
CLOSE = '</script>'


def page(role=None, pid=1, candidate=False):
    if candidate and role is None:
        raise ValueError("one role required for the full schedule")
    groups = (role,) if role else ROLES
    schedules = {key:plan(key, pid+ROLES.index(key) if not role else pid) for key in groups}
    samples = {}
    for k, rows in schedules.items():
        if k == "measure":
            wanted = PROBES
        elif k == "calibrate":
            wanted = ("lag00","mid","lag04","blank")
        else:
            wanted = ("now","late4","third4","now")
        seen = []
        for name in wanted:
            seen.append(next(i for i,row in enumerate(rows)
                             if row["probe"]==name and i not in seen))
        samples[k] = seen
    payload = dict(source="candidate" if candidate else "rehearsal", sets=schedules,
                   samples=samples, step=STEP_MS, rest=REST_MS, fields=FIELDS)
    template=(BASE/"task131.html").read_text(encoding="utf-8")
    start=template.index(OPEN)+len(OPEN)
    stop=template.index(CLOSE,start)
    body=json.dumps(payload,separators=(",",":")).replace("<",r"\u003c")
    return template[:start]+body+template[stop:]
