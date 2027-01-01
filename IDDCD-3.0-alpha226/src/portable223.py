"""Rebuild both local packages in a temporary directory and alternate entry points.

Only use a trusted copy of the research project. No existing actor directory
is opened. The two trajectories intentionally share a *new empty* journal ID.
"""
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build223 import BASE,app,release,invoke,digest
from kernel223 import study_id


def status(lines):
    state=json.loads(lines[-1])
    for k in ("recovered_from","replayed","rebuilt","preserved"):
        state.pop(k,None)
    return state


def check(root):
    program=app(root)
    archive=release(root,False)
    with ZipFile(archive) as z:
        z.extractall(root)
    source=root/archive.stem/"iddcd223.py"
    flags=["--scene","wide48","--seed","32300012","--mode","adaptive223"]
    def run(driver,path,until):
        return invoke(root,driver,"run","--dir",path,"--until",str(until),*flags,"--trace").splitlines()
    run(program,"alternate",0)
    shutil.copytree(root/"alternate",root/"continuous")
    first=run(program,"alternate",1023)
    boundary=run(source,"alternate",1024)
    tail=run(program,"alternate",1220)
    reopened=invoke(root,source,"status","--dir","alternate",*flags).splitlines()
    reference=run(source,"continuous",1220)
    resend=run(program,"continuous",1220)
    events=first[:-1]+boundary[:-1]+tail[:-1]
    if not (events==reference[:-1] and len(events)==1220 and len(resend)==1):
        raise ValueError("journal crossover changed the event stream")
    result=status(reference)
    if any(status(lines)!=result for lines in (tail,reopened,resend)):
        raise ValueError("state differs after reopening")
    if (result["mode"],result["base_mode"],result["study"])!=("adaptive223","adaptive222",study_id()):
        raise ValueError("wrong active or inherited policy")
    donor=invoke(root,program,"example","--json","--export","teacher.json")
    matches=invoke(root,program,"example","--json","--import","teacher.json")
    other=invoke(root,source.parent/"example223.py","--json","--import","teacher.json")
    if matches!=other or json.loads(matches)["authorized_at_import"]!=0 or json.loads(donor)["rules_retained"]!=1:
        raise ValueError("unmatched imported rule or authority")
    return dict(app=digest(program),model=digest(archive),steps=len(events),study=result["study"],
                mode=result["mode"],base_mode=result["base_mode"],initial_votes=0)


if __name__=="__main__":
    with TemporaryDirectory(prefix=BASE+"-") as folder:
        print(json.dumps(check(Path(folder)),sort_keys=True))
