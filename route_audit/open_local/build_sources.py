"""Build immutable UMANS function bodies with a snapshot-only driver."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

from prepare import BUILD, ROOT, prepare


def extract(source, symbol):
    # Start at the actual out-of-class definition; all selected functions use
    # an unindented closing brace. Keep all whitespace and bytes in its body.
    pattern = rb"^(?:int|float) " + re.escape(symbol.encode()) + rb"\(.*?^\}"
    match = re.search(pattern, source.read_bytes(), flags=re.M | re.S)
    if match is None:
        raise ValueError(f"Cannot locate {symbol} in {source}")
    return match.group()


def build():
    prepare()
    manifest = {}
    for version in ("2019", "2026"):
        old = version == "2019"
        base = BUILD / ("upstream" if old else "engine")
        src = base / "src" if old else base
        inc = base / "include" if old else base
        names = ["SolveQuadraticEquation", "ComputeTimeToCollision", "ComputeTimeToFirstCollision"]
        if not old:
            names += ["ComputeTimeToCollision_LineSegment", "ComputeTimeToCollision_LineSegmentInterior"]
        funcs = {f"CostFunction::{sym}": src / "core" / "costFunction.cpp" for sym in names}
        funcs["VanToll::GetCost"] = src / "CostFunctions" / "VanToll.cpp"
        bodies = {name: extract(path, name) for name, path in funcs.items()}
        # Generate declarations from the same signatures as the compiled definitions.
        for cls in ("CostFunction", "VanToll"):
            decl = []
            for name, body in bodies.items():
                if name.startswith(cls + "::"):
                    decl.append(body.split(b"{", 1)[0].strip().replace((cls + "::").encode(), b"") + b";")
            (BUILD / f"decl{cls}{version}.inc").write_bytes(b"\n".join(decl) + b"\n")
        (BUILD / f"bodies{version}.inc").write_bytes(b"\n\n".join(bodies.values()) + b"\n")
        args = ["g++", "-std=c++17", "-O2", "-fno-fast-math", "-ffp-contract=off", f"-DYEAR={version}",
                "-I" + str(inc.relative_to(ROOT)), "score.cpp"]
        if old:
            args.append(str((src / "tools/vector2D.cpp").relative_to(ROOT)))
        args.extend(["-o", f"build/score{version}.exe"])
        subprocess.run(args, cwd=ROOT, check=True)
        manifest[version] = {"command": args, "function_sha256": {
            n: hashlib.sha256(b).hexdigest() for n, b in bodies.items()}}
    manifest["compiler"] = subprocess.check_output(["g++", "--version"], text=True).splitlines()[0]
    (ROOT / "build_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
