"""Use the identical validated solver and control exercised in the separate UTurn study."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
import pandas as pd
from measure_overlap import inspect

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BRANCH=ROOT/"search90/nonpenetration"


def run(case):
    mode,geo,v=case
    scene=HERE/"inputs"/geo/"paired/scenes/circle.scene"
    out=HERE/"contact_projection"/mode/geo/v
    exe=BRANCH/("build/control.exe" if mode=="control" else "build_refined/projected.exe")
    stat=out/"status.txt"
    if not stat.exists():
        result=subprocess.run([str(exe),str(scene.relative_to(ROOT)),v,str(out.relative_to(ROOT))],
                              cwd=ROOT,capture_output=True,text=True)
        stat.write_text(f"{result.returncode}\n{result.stderr}")
    cause=stat.read_text().splitlines()
    status=int(cause[0])
    fields=dict(mode=mode,geometry=geo,variant=v,status=status,cause=" ".join(cause[1:]),
                exe_sha256=hashlib.sha256(exe.read_bytes()).hexdigest())
    if status==0:fields.update(inspect((geo,v,5000),override=out))
    return fields


if __name__=="__main__":
    with ThreadPoolExecutor(3) as pool:
        rows=list(pool.map(run,[(m,g,v) for m in ("control","strict") for g in ("aligned","pixels") for v in ("ca","std","std05")]))
    pd.DataFrame(rows).to_csv(HERE/"nonpenetration.csv",index=False)
