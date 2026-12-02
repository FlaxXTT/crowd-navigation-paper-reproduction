"""Build and run the registered simulations from the project root."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VARIANTS = ('ca','std','std20','std05','std01s','streams','streams20','streams05','streams01s','complete')
CASES = {**{scene: VARIANTS for scene in ('ut_one','ut_two','ut_guide')},
         'circle': ('ca','std','std05'), 'circle_guide': ('std',), 'demo': ('ca','std','std20')}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('runs/blind/raw'))
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--scene', choices=CASES, action='append')
    parser.add_argument('--variant', choices=VARIANTS, action='append')
    parser.add_argument('--ticks', type=int, help='optional short diagnostic run')
    args = parser.parse_args()
    os.chdir(ROOT)
    output = args.output.resolve()
    output.mkdir(exist_ok=True, parents=True)
    build = ROOT / 'build'
    build.mkdir(exist_ok=True)
    binary = build / ('sim.exe' if os.name=='nt' else 'sim')
    compiler = os.environ.get('CXX','g++')
    command = [compiler,'-std=c++17','-O3','-DNDEBUG','-Iexperiment/vendor',
               'experiment/sim.cpp','experiment/planning.cpp','experiment/local.cpp',
               '-o',str(binary.relative_to(ROOT))]
    subprocess.run(command,check=True)
    version = subprocess.check_output([compiler,'--version'],text=True).splitlines()[0]
    sources = [*HERE.glob('*.cpp'),*HERE.glob('*.hpp'),HERE/'scenes.py']
    vendor = HERE/'vendor'
    if vendor.exists():
        sources.extend(p for p in vendor.rglob('*') if p.is_file())
    hashes = {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(sources)}
    cases = [(s,v) for s,variants in CASES.items() if not args.scene or s in args.scene
             for v in variants if not args.variant or v in args.variant]
    if not cases:
        parser.error('No registered configuration matches this selection')

    def run(scene,variant):
        name = f'{scene}__{variant}'
        folder = output/name
        input_file = Path('experiment/scenes')/(scene+'.scene')
        signature = dict(scene=scene,variant=variant,tick_limit=args.ticks,input_sha256=sha(input_file),
                         sources_sha256=hashes,compiler=version,build_command=command)
        if folder.exists():
            saved = json.loads((folder/'run.json').read_text(encoding='utf-8'))
            if saved['inputs']!=signature or any(sha(folder/f)!=h for f,h in saved['outputs'].items()):
                raise RuntimeError(f'{name}: existing inputs or outputs differ; choose a new output directory.')
            return name+' verified'
        temporary = Path(tempfile.mkdtemp(prefix=name+'.',dir=output))
        # A relative argument keeps narrow MinGW argv independent of non-ASCII ancestor folders.
        executable_args = [str(binary),str(input_file),variant,os.path.relpath(temporary,ROOT)]
        if args.ticks is not None:
            executable_args.append(str(args.ticks))
        subprocess.run(executable_args,check=True)
        fields = {p.name:sha(p) for p in sorted(temporary.glob('*.csv'))}
        meta = dict(inputs=signature,outputs=fields,platform=platform.platform(),
                    logical_processors=os.cpu_count(),python=sys.version,parallel_process_limit=args.jobs)
        (temporary/'run.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
        temporary.rename(folder)
        return name+' finished'

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [pool.submit(run,s,v) for s,v in cases]
        for future in as_completed(pending):
            print(future.result(),flush=True)


if __name__=='__main__':
    main()
