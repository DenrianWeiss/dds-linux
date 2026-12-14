from pathlib import Path
import subprocess,json,hashlib
root=Path('RG-DDS-firmware-20261212')
m=json.loads((root/'manifest.json').read_text())
p=next(x for x in m['gpt_partitions']['4'] if x['name']=='recovery_b')
z=subprocess.Popen(['zstd','-dc',root/'lun4.img.zst'],stdout=subprocess.PIPE)
dest=Path('work/stock/b')
with open(dest/'recovery.img','wb') as f:
 for i in range(0,m['lun_sector_counts'][4],2048):
  buf=z.stdout.read(2048*4096)
  assert len(buf)==2048*4096
  if i+2048>p['first_sector'] and i<=p['last_sector']:
   f.write(buf[max(0,p['first_sector']-i)*4096:(p['last_sector']+1-i)*4096])
assert z.wait()==0
for name in ['vbmeta','vbmeta_system','dtbo','vendor_boot']:
 l=dest/(name+'.img')
 if not l.exists():l.symlink_to('../'+name+'_b.img')
d=subprocess.check_output(['python3','work/avbtool.py','calculate_vbmeta_digest','--image',dest/'vbmeta.img','--hash_algorithm','sha256'],text=True).strip()
print('backup vbmeta digest',d)
live=Path('work/before-flash.txt').read_text().splitlines()[0].strip()
print('Android vbmeta digest',live)
assert d==live
