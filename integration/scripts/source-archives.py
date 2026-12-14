"""Archive only the public feature source trees, without local build state."""
from pathlib import Path
import tarfile,hashlib
root=Path('sources').resolve()
out=Path('out/sources')
out.mkdir(exist_ok=True)
records=[]
for tree in sorted(root.iterdir()):
    if not tree.is_dir(): continue
    pkg=out/(tree.name+'.tar.gz')
    with tarfile.open(pkg,'w:gz',dereference=True) as archive:
        for file in sorted(tree.rglob('*')):
            if not file.is_file() or '__pycache__' in file.parts or file.name.startswith('.'):continue
            assert file.resolve().is_relative_to(root)
            archive.add(file,arcname=file.relative_to(root))
    with tarfile.open(pkg) as check:
        assert tree.name+'/README.md' in check.getnames()
        for item in check:
            assert item.isfile() and check.extractfile(item).read()==(root/item.name).read_bytes(),item.name
    records.append(hashlib.sha256(pkg.read_bytes()).hexdigest()+'  '+pkg.name)
(out/'SHA256SUMS').write_text('\n'.join(records)+'\n')
