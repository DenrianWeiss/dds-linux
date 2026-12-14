"""Extract system_ext_a for the Bionic runtime, using the firmware LUN0 backup only."""
from pathlib import Path
import subprocess,struct,json
fw=Path('RG-DDS-firmware-20261212')
m=json.loads((fw/'manifest.json').read_text())
part=next(i for i in m['gpt_partitions']['0'] if i['name']=='super')
data=Path('work/super').read_bytes()
n,_,idx,count,_=struct.unpack_from('<36s4I',data,0x3100+8*52)
assert n.rstrip(b'\0')==b'system_ext_a' and count==1
size,kind,offset,dev=struct.unpack_from('<QIQI',data,0x33d8+idx*24)
assert kind==dev==0 and offset+size<=(part['last_sector']-part['first_sector']+1)*8
z=subprocess.Popen(['zstd','-dc',fw/'lun0-prefix.img.zst'],stdout=subprocess.PIPE)
def copy(length,out=None):
 while length:
  block=z.stdout.read(min(length,4<<20))
  if not block: raise IOError('incomplete input')
  if out:out.write(block)
  length-=len(block)
copy(part['first_sector']*4096+offset*512)
with open('work/system_ext_a.raw','wb') as f:copy(size*512,f)
z.stdout.close()
z.wait()
