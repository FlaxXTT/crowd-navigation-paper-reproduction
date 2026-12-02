"""Compile fixture and regression tests against the integrated sources and current header."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
EXP=ROOT/'experiment'


def main():
    cases=[('heading',HERE/'heading_checks.cpp','local.cpp'),
           ('contact',HERE/'contact_variant/contact_checks.cpp','local.cpp'),
           ('local_regression',EXP/'tests/local_checks.cpp','local.cpp'),
           ('planning_regression',EXP/'tests/planning_checks.cpp','planning.cpp')]
    results={}
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        build=Path(tmp)
        tests=build/'tests'
        tests.mkdir()
        shutil.copy(HERE/'src/model.hpp',build/'model.hpp')
        for label,fixture,module in cases:
            target=tests/fixture.name
            shutil.copy(fixture,target)
            binary=build/(label+'.exe' if os.name=='nt' else label)
            subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O2','-I'+str(build),
                            '-I'+str(EXP/'vendor'),str(target),str(HERE/'src'/module),'-o',str(binary)],check=True)
            output=subprocess.check_output([str(binary)],cwd=ROOT,text=True)
            results[label]=output.strip().splitlines()
    dest=HERE/'results'
    dest.mkdir(exist_ok=True)
    (dest/'combined_checks.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print({name:lines[-1] for name,lines in results.items()})


if __name__=='__main__':main()
