"""Seal the blind experiment in a verifiable ZIP before consulting paper results."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'freeze' / 'blind.zip'
RECEIPT = ARCHIVE.with_suffix('.json')
INPUTS = ('blind', 'experiment', 'runs/blind', 'audit/accepted_blind', 'tools/freeze.py',
          'audit/prompts/mask_critic.txt', 'audit/prompts/mask_ruling.txt',
          'audit/prompts/implementation_critic.txt', 'audit/prompts/implementation_ruling.txt')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inputs():
    for name in INPUTS:
        path = ROOT / name
        if not path.exists():
            raise FileNotFoundError(path)
        files = [path] if path.is_file() else sorted(path.rglob('*'))
        for file in files:
            if file.is_file() and '__pycache__' not in file.parts:
                yield file


def seal():
    if ARCHIVE.exists() or RECEIPT.exists():
        raise FileExistsError('Existing freeze found. Use verify.')
    files = list(inputs())
    ARCHIVE.parent.mkdir(exist_ok=True)
    with ZipFile(ARCHIVE, 'x', compression=ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(file, file.relative_to(ROOT).as_posix())
    with ZipFile(ARCHIVE) as archive:
        manifest = {name: digest(archive.read(name)) for name in archive.namelist()}
    receipt = dict(sealed_utc=datetime.now(timezone.utc).isoformat(),
                   paper_sha256=digest((ROOT / 'paper.pdf').read_bytes()),
                   zip_sha256=digest(ARCHIVE.read_bytes()), files=manifest)
    with RECEIPT.open('x', encoding='utf-8') as stream:
        json.dump(receipt, stream, indent=2, ensure_ascii=False)


def verify():
    receipt = json.loads(RECEIPT.read_text(encoding='utf-8'))
    if digest(ARCHIVE.read_bytes()) != receipt['zip_sha256']:
        raise ValueError('Archive digest mismatch')
    if digest((ROOT / 'paper.pdf').read_bytes()) != receipt['paper_sha256']:
        raise ValueError('Source PDF digest mismatch')
    with ZipFile(ARCHIVE) as archive:
        actual = {name: digest(archive.read(name)) for name in archive.namelist()}
    if actual != receipt['files']:
        raise ValueError('Archive inventory mismatch')
    current = {file.relative_to(ROOT).as_posix(): digest(file.read_bytes()) for file in inputs()}
    if current != actual:
        raise ValueError('Live blind files differ from the sealed archive')
    print(f'Verified {len(actual)} blind files and source PDF. SHA-256 {receipt["zip_sha256"]}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['seal', 'verify'])
    if parser.parse_args().action == 'seal':
        seal()
    verify()
