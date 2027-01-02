"""Read-only rerun of the independent development probes on the sealed controller."""
from pathlib import Path
import subprocess,sys,tempfile
root=Path(__file__).resolve().parent
for name in ("retest","filter","cases","boundaries","group"):
    with tempfile.TemporaryDirectory() as fresh:
        got=subprocess.run([sys.executable,"-BES",str(root/(name+".py"))],
                       cwd=fresh,capture_output=True,check=True).stdout
    truth=(root/(name+".txt")).read_bytes()
    if got.strip()!=truth.strip():
        raise ValueError((name,"different observation",got))
    print(name,"matched",flush=True)
