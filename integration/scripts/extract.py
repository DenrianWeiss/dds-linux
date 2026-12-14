import glob,json,struct,subprocess,pathlib
from pathlib import Path
root=Path(glob.glob('RG-DDS-firmware-*')[0])
m=json.loads((root/'manifest.json').read_text())
def extract(lun,names):
 p=subprocess.Popen(['zstd','-q','-dc',root/f'lun{lun}{"-prefix" if not lun else ""}.img.zst'],stdout=subprocess.PIPE)
 pos=0
 for part in sorted(m['gpt_partitions'][str(lun)],key=lambda x:x['first_sector']):
  n=part['name']
  if n not in names:continue
  start=4096*part['first_sector']
  while pos<start:
   data=p.stdout.read(min(8388608,start-pos))
   assert data
   pos+=len(data)
  size=min((part['last_sector']+1)*4096-pos,names[n])
  data=p.stdout.read(size)
  assert len(data)==size
  Path('work/'+n).write_bytes(data)
  pos+=size
 p.stdout.close();p.wait()
extract(4,{'vendor_boot_a':200<<20,'dtbo_a':64<<20,'modem_a':350<<20,'bluetooth_a':4<<20,'dsp_a':64<<20})
extract(0,{'super':1<<20})
b=Path('work/vendor_boot_a').read_bytes()
u=lambda i:struct.unpack_from('<I',b,i)[0]
print(b[:8],u(12),u(24),u(2100),u(2112),u(2116),u(2124),b[28:2076].strip(b'\0'))
off=4096+((u(24)+4095)&~4095)
Path('work/dtb').write_bytes(b[off:off+u(2100)])
t=off+((u(2100)+4095)&~4095)
for i in range(u(2116)):
 a=t+i*u(2120);s=u(a);o=u(a+4)
 print(i,s,o,u(a+8),b[a+12:a+44])
 Path('work/ram'+str(i)).write_bytes(b[4096+o:4096+o+s])
print(b[t+((u(2112)+4095)&~4095):][:u(2124)])
b=Path('work/super').read_bytes()
parts={}
for i in range(14):
 n,_,idx,count,_=struct.unpack_from('<36s4I',b,0x3100+i*52)
 n=n.rstrip(b'\0').decode()
 if n in ['vendor_a','odm_a','vendor_dlkm_a','system_dlkm_a']:
  assert count==1
  size,kind,start,dev=struct.unpack_from('<QIQI',b,0x33d8+idx*24)
  assert kind==dev==0
  parts[start*512+8712*4096]=(n,size*512)
p=subprocess.Popen(['zstd','-q','-dc',root/'lun0-prefix.img.zst'],stdout=subprocess.PIPE)
pos=0
for start,(n,size) in sorted(parts.items()):
 print(n,size,flush=True)
 while pos<start:
  data=p.stdout.read(min(8388608,start-pos))
  assert data
  pos+=len(data)
 with open('work/'+n,'wb') as f:
  while size:
   data=p.stdout.read(min(size,8388608))
   assert data
   f.write(data);pos+=len(data);size-=len(data)
p.stdout.close();p.wait()
import zlib
b=Path('boot_a.img').read_bytes()
pos=b.index(b'IKCFG_ST')+8
Path('work/config').write_bytes(zlib.decompress(b[pos:],31))
