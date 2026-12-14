#!/usr/bin/env python3
"""Recreate the unified DDS build tree in a new directory, with ordinary files."""
import argparse, shutil
from pathlib import Path
base=Path(__file__).resolve().parent
def files(root):
    for p in sorted(root.rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('.'):
            yield p
def assemble(dest):
    dest=dest.resolve()
    if dest.is_relative_to(base): raise SystemExit('Choose a fresh directory outside projects/')
    dest.mkdir(parents=True,exist_ok=False)
    def put(src,target):
        if src.is_symlink():raise ValueError(src)
        p=dest/target
        if p.exists():
            if src.read_bytes()!=p.read_bytes():raise ValueError('Conflicting files: '+str(target))
            return
        p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,p)
    for group in ['boot-picker','keyboard','kernel','userspace','integration']:
        folder=base/group
        if not (folder/'README.md').exists(): raise ValueError('Missing project '+group)
        features=sorted(d for d in folder.iterdir() if d.is_dir() and not d.name.startswith('.')) if group=='userspace' else [folder]
        for feature in features:
            for src in files(feature):
                rel=src.relative_to(feature)
                if group!='integration' and rel.parts[0] in ('scripts','desktop','kernel','loader','font','README.md'):
                    put(src,Path('sources')/feature.name/rel)
                if group=='kernel' and str(rel)=='upstream/kernel.tar.gz':
                    put(src,'work/kernel.tar.gz')
                if rel.parts[0] in ('scripts','desktop','kernel','loader','font'):
                    put(src,rel)
    for p in ['scripts/rebuild.sh','scripts/pack.py','loader/init','desktop/dds-keyboard','scripts/root.sh','scripts/qca-nvm.py','sources/boot-picker/font/OFL.txt']:
        if not (dest/p).is_file():raise ValueError('Missing '+p)
    for d in ['work','out']:(dest/d).mkdir(exist_ok=True)
    print('Ready:',dest)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('dest',type=Path)
    assemble(parser.parse_args().dest)
