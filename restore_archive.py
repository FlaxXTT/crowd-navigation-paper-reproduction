"""Verify and restore the complete paper reproduction workspace from Release assets."""
import argparse
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def digest(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def restore(assets, target):
    catalog = json.loads((assets/'archives.json').read_text(encoding='utf8'))
    members = {}
    with (assets/'files.csv').open(encoding='utf8',newline='') as f:
        for row in csv.DictReader(f):
            bucket = members.setdefault(row['archive'], {})
            if row['path'] in bucket:
                raise ValueError(f'Duplicate manifest path: {row["path"]}')
            bucket[row['path']] = row
    for blob in catalog['archives']:
        path = assets/blob['name']
        if path.stat().st_size != blob['size'] or digest(path) != blob['sha256']:
            raise ValueError(f'Wrong size or digest: {path.name}')
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError('Choose an empty destination directory')
    target.mkdir(parents=True,exist_ok=True)
    claimed = set()
    for blob in catalog['archives']:
        name = blob['name']
        expected = members[name]
        with zipfile.ZipFile(assets/name) as z:
            actual = z.infolist()
            if len(actual) != blob['files'] or len(actual) != len(expected):
                raise ValueError(f'File count differs: {name}')
            for member in actual:
                posix = PurePosixPath(member.filename)
                if (member.is_dir() or not posix.parts or posix.is_absolute() or '..' in posix.parts
                        or any(':' in x or '\\' in x for x in posix.parts)):
                    raise ValueError(f'Invalid archive path: {member.filename}')
                if member.filename.casefold() in claimed:
                    raise ValueError(f'Duplicate restore path: {member.filename}')
                claimed.add(member.filename.casefold())
                row = expected[member.filename]
                if member.file_size != int(row['size']):
                    raise ValueError(f'Unexpected member size: {member.filename}')
                output = target.joinpath(*posix.parts)
                output.parent.mkdir(parents=True,exist_ok=True)
                verify = hashlib.sha256()
                with z.open(member) as source, output.open('xb') as out:
                    for block in iter(lambda: source.read(1024**2), b''):
                        out.write(block)
                        verify.update(block)
                if verify.hexdigest() != row['sha256']:
                    raise ValueError(f'Corrupt member: {member.filename}')
    if len(claimed) != sum(len(group) for group in members.values()):
        raise ValueError('Manifest contains unprocessed archives or files')
    print(f'Verified and restored {len(claimed):,} files')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('assets',type=Path)
    p.add_argument('destination',type=Path)
    a=p.parse_args()
    restore(a.assets,a.destination)
