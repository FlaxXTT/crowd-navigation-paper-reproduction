"""Use sparse active-set Newton only when the C++ contact certificate rejects a frame."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from active_dual import refine
from dual_rescue import solve


if __name__=='__main__':
    solve(Path(sys.argv[1]),refine)
