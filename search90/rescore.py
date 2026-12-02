"""Invoke the locked scoring script with the installed scientific dependencies."""
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent

def main():
    if sys.path and sys.path[0]==str(HERE):
        sys.path.pop(0)

    # Load pandas before the bottleneck experiment directory becomes importable.
    import pandas

    sys.path.insert(0,str(HERE))
    runpy.run_path(str(HERE/'score.py'),run_name='__main__')


if __name__=='__main__':
    main()
