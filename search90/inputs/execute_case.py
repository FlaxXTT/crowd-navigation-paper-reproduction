"""Run safely into a new directory; validate deterministic outputs on repetition."""
import filecmp
from pathlib import Path
import subprocess
import tempfile


def launch(exe,path,variant,out,root):
    def invoke(dest):
        subprocess.run([str(exe),str(path.relative_to(root)),variant,str(dest.relative_to(root))],
                       cwd=root,check=True,capture_output=True)
    if not out.exists() or not any(out.iterdir()):
        invoke(out)
        return
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        staging=Path(tmp)
        invoke(staging)
        for name in ("individuals.csv","frames.csv","trace.csv","events.csv"):
            if not filecmp.cmp(staging/name,out/name,shallow=False):
                raise RuntimeError(f"Re-run differs from saved output: {out/name}")
