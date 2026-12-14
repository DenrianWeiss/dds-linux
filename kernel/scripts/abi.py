from pathlib import Path
import subprocess,sys,collections
syms={}
if len(sys.argv)>1:
 for line in Path(sys.argv[1]).read_text().splitlines():
  crc,sym,*_=line.split()
  syms[sym]=int(crc,16)
else:
 for p in Path('/release').rglob('.*.o.cmd'):
  for line in p.read_bytes().splitlines():
   if line.startswith(b'#SYMVER '):
    _,name,crc=line.split()
    syms[name.decode()]=int(crc,16)
mods=list(Path('work/vendor/lib/modules').glob('*.ko'))+list(Path('/extract/vendor_dlkm_a/lib/modules').glob('*.ko'))
for m in mods:
 for l in subprocess.run(['modprobe','--show-exports',m],text=True,capture_output=True).stdout.splitlines():
  crc,name=l.split()
  syms.setdefault(name,int(crc,16))
bad=collections.Counter()
errors=[]
for m in mods:
 for l in subprocess.check_output(['modprobe','--show-modversions',m],text=True).splitlines():
  crc,name=l.split()
  if name in syms and syms[name]!=int(crc,16) or len(sys.argv)>1 and name not in syms:
   bad[name]+=1
   errors.append(f'{m} {name} {crc} {syms.get(name,-1):#x}')
print(f'Symbols indexed: {len(syms)}\nModule files: {len(mods)}\nMissing or incompatible symbol references: {len(errors)}')
if errors:print(bad.most_common(25))
Path('work/mismatch.txt').write_text('\n'.join(errors))
if len(sys.argv)>1 and (errors or not mods):sys.exit(1)
