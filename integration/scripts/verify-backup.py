#!/usr/bin/env python3
from pathlib import Path
import hashlib,subprocess,json,struct,zlib
root=Path('RG-DDS-firmware-20261212')
m=json.loads((root/'manifest.json').read_text())
sha={k:v for v,k in (l.split() for l in (root/'SHA256SUMS').read_text().splitlines())}
assert set(sha)=={i['file'] for i in m['images']} and len(sha)==9
bs=m['sector_bytes']
assert bs==4096
out=Path('work/stock')
out.mkdir(exist_ok=True)
names={'boot','init_boot','vendor_boot','dtbo','vbmeta','vbmeta_system','vbmeta_vendor'}
def digest(p):
 with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
for lun in [4,1,2,3,5,6,7,0]:
 parts=m['gpt_partitions'].get(str(lun),[])
 extent=0
 first=last=b''
 for img in sorted([i for i in m['images'] if i['lun']==lun],key=lambda i:i['start_sector']):
  n=img['file']; p=root/n
  if img['start_sector']!=extent:
   ex=m['excluded']
   assert lun==ex['lun']==0 and ex['name']=='userdata' and extent==ex['first_sector'] and img['start_sector']==ex['last_sector']+1
  extent=img['start_sector']+img['sector_count']
  assert p.stat().st_size==img['compressed_bytes'] and digest(p)==img['compressed_sha256']==sha[n]
  print(n,'compressed OK',flush=True)
  z=subprocess.Popen(['zstd','-dc',p],stdout=subprocess.PIPE)
  h=hashlib.sha256();pos=img['start_sector']*bs
  files={}
  for a in parts:
   if a['name'].rsplit('_',1)[0] in names and pos<=a['first_sector']*bs<extent*bs:
    files[a['name']]=(a['first_sector']*bs,(a['last_sector']+1)*bs,(out/(a['name']+'.img')).open('wb'))
  while buf:=z.stdout.read(8388608):
   h.update(buf)
   if pos==0:first=buf[:bs*6]
   last=(last+buf[-bs*5:])[-bs*5:]
   for a,b,f in files.values():
    if pos<b and pos+len(buf)>a:f.write(buf[max(a-pos,0):b-pos])
   pos+=len(buf)
  assert z.wait()==0 and pos==extent*bs and img['raw_bytes']==bs*img['sector_count'] and h.hexdigest()==img['raw_sha256']
  print(n,'uncompressed OK',img['raw_bytes'],flush=True)
  for name,(a,b,f) in files.items():
   f.close();path=Path(f.name);assert path.stat().st_size==b-a
   if name.split('_')[0] in ('boot','init'):
    assert digest(path)==digest(root/'boot-images'/path.name)
    if name.endswith('_a'):assert digest(path)==digest(Path(path.name))
    print(name,'partition copy OK',digest(path),flush=True)
    slot=out/name[-1];slot.mkdir(exist_ok=True)
    link=slot/(name[:-2]+'.img')
    if not link.is_symlink():link.symlink_to('../'+path.name)
    assert link.resolve()==path.resolve()
    subprocess.run(['python3','work/avbtool.py','verify_image','--image',link],check=True)
 assert extent==m['lun_sector_counts'][lun]
 if parts:
  for block,lba in [(first,1),(last,extent-1)]:
   offset=bs if lba==1 else len(block)-bs
   hdr=bytearray(block[offset:offset+bs])
   assert hdr[:8]==b'EFI PART'
   size,crc=struct.unpack_from('<II',hdr,12)
   hdr[16:20]=bytes(4)
   assert zlib.crc32(hdr[:size])==crc
   table,count,entry,checksum=struct.unpack_from('<QIII',hdr,72)
   j=(table-lba)*bs+offset
   t=block[j:j+count*entry]
   assert zlib.crc32(t)==checksum
   got={}
   for j in range(0,len(t),entry):
    if any(t[j:j+16]):got[t[j+56:j+128].decode('utf-16le').strip('\0')]=struct.unpack_from('<QQ',t,j+32)
   assert got=={a['name']:(a['first_sector'],a['last_sector']) for a in parts},(lun,got)
  print('GPT primary+backup OK',lun,len(parts),flush=True)
print('PASS: all LUNs except userdata; both slots checked')
