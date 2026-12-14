"""Read back only the RG DDS B boot pair via QDL, leaving the device in EDL."""
import argparse,hashlib,subprocess,json,os,tempfile,shutil
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--read',action='store_true',help='perform actual read, otherwise run offline QDL dry-run')
p.add_argument('--qdl',default=shutil.which('qdl') or '/private/tmp/dds-qdl-build/qdl')
args=p.parse_args()
os.chdir(Path(__file__).resolve().parents[1])
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
loader=Path('xbl_s_devprg_ns.melf')
if digest(loader)!='6965176655fa2f7b767b6a3a4ea1aea2a70e621ec4ac8bfc4b82ee47fccbe27b':
 raise SystemExit('Unexpected loader digest')
m=json.loads(Path('RG-DDS-firmware-20261212/manifest.json').read_text())
cmd=[args.qdl,'--storage=ufs','--skip-reset']
if not args.read:cmd.append('--dry-run')
cmd.append(str(loader))
with tempfile.TemporaryDirectory(dir='work') as td:
 pairs=[]
 for name,start,count in [('boot_b',457494,24576),('init_boot_b',680982,2048)]:
  part=next(x for x in m['gpt_partitions']['4'] if x['name']==name)
  src=Path('out',name[:-2]+'.img')
  if (part['first_sector'],part['last_sector'],m['sector_bytes'],src.stat().st_size)!=(start,start+count-1,4096,count*4096):
   raise SystemExit('Partition geometry mismatch')
  dst=Path(td,name+'.img')
  cmd+=['read',f'4/{start}+{count}',str(dst)]
  pairs.append((src,dst))
 subprocess.run(cmd,check=True,timeout=180)
 if args.read:
  ok=True
  for src,dst in pairs:
   d=digest(dst)
   match=d==digest(src)
   print(dst.name,d,'MATCH' if match else 'MISMATCH')
   ok &= match
  if not ok: raise SystemExit(1)
 else:print('Offline dry-run only. No device read.')
