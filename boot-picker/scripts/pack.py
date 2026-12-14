#!/usr/bin/env python3
from pathlib import Path
import struct,subprocess,gzip,sys,hashlib
def run(*args,data=None):
 return subprocess.check_output(args,input=data)
def align(b,n=4):
 return b+bytes(-len(b)%n)
def unpack(b):
 i=0
 while True:
  assert b[i:i+6]==b'070701'
  h=[int(b[i+j:i+j+8],16) for j in range(6,110,8)]
  name=b[i+110:i+109+h[11]].decode()
  if name=='TRAILER!!!':break
  i=(i+110+h[11]+3)&~3
  yield name,h,b[i:i+h[6]]
  i=(i+h[6]+3)&~3
def archive(entries):
 result=[]
 for n,h,d in entries:
  n=n.encode()+b'\0'
  h[11]=len(n)
  result.extend([align(b'070701'+b''.join(b'%08x'%v for v in h)+n),align(d)])
 return align(b''.join(result),512)
def modules():
 p=Path('work/vendor/lib/modules')
 deps={}
 for line in (p/'modules.dep').read_text().splitlines():
  a,b=line.split(':')
  deps[Path(a).name]=[Path(x).name for x in b.split()]
 # Android modules.load covers multiple SoCs. DT matching selects drivers.
 lookup={n[:-3].replace('-','_'):n for n in deps}
 before={}
 for line in (p/'modules.softdep').read_text().splitlines():
  fields=line.split()
  if len(fields)>3 and fields[0]=='softdep' and fields[2]=='pre:':
   seq=fields[3:fields.index('post:') if 'post:' in fields else None]
   before[fields[1].replace('-','_')]=[lookup[x.replace('-','_')] for x in seq if x.replace('-','_') in lookup]
 ordered={}
 active=set()
 def add(n):
  if n in ordered:return
  if n in active:raise ValueError('module cycle: '+n)
  active.add(n)
  for dep in before.get(n[:-3].replace('-','_'),[]): add(dep)
  for dep in reversed(deps[n]):add(dep)
  active.remove(n)
  ordered[n]=True
 for n in (p/'modules.load').read_text().split():
  if not any(x in n for x in ('ufs','icc-test','icc-debug')): add(n)
 for n in ('gpucc-cliffs pinctrl-spmi-gpio pm8941-pwrkey qcom-pon i2c-msm-geni spi-msm-geni qti-fixed-regulator qcom_glink qcom_glink_smem pmic_glink ucsi_glink qti_battery_charger phy-generic repeater repeater-qti-pmic-eusb2 phy-msm-snps-eusb2 phy-msm-ssusb-qmp eud dwc3-msm pwm-qti-lpg qcom-spmi-wled qpnp-lcdb-regulator qpnp-amoled-regulator panel_event_notifier msm_hw_fence msm_drm').split(): add(n+'.ko')
 return ''.join('/lib/modules/'+n+'\n' for n in ordered).encode()
def repack(name,payload,offset):
 b=Path('RG-DDS-firmware-20261212/boot-images/'+name+'_b.img').read_bytes()
 assert b[:8]==b'ANDROID!' and struct.unpack_from('<I',b,40)[0]==4
 hdr=bytearray(b[:4096])
 struct.pack_into('<I',hdr,offset,len(payload))
 path=Path('out/'+name+'.img')
 path.write_bytes(align(hdr+payload,4096))
 avb=[sys.executable,'work/avbtool.py']
 run(*avb,'add_hash_footer','--image',path,'--partition_name',name,'--partition_size',str(len(b)),'--hash_algorithm','sha256','--salt',hashlib.sha256(payload).hexdigest(),'--prop',f'com.android.build.{name}.os_version:14','--prop',f'com.android.build.{name}.security_patch:2026-04-05')
 print(run(*avb,'verify_image','--image',path).decode())
def ramdisk():
 b=Path('RG-DDS-firmware-20261212/boot-images/init_boot_b.img').read_bytes()
 raw=run('lz4','-dc',data=b[4096:4096+struct.unpack_from('<I',b,12)[0]])
 entries=[('init.android' if n=='init' else n,h,d) for n,h,d in unpack(raw)]
 assert any(n=='init.android' and d.startswith(b'\x7fELF') for n,h,d in entries)
 for n,m,d in [('dds',0o40755,b''),('dds/config',0o40755,b''),*[(f'dds/menu{i}.zst',0o100644,Path(f'work/menu{i}.zst').read_bytes()) for i in range(13)],*[(f"dds/{n}",0o100644,Path(path).read_bytes()) for n,path in [("usb-font.raw","work/usb-font.raw"),("install","loader/install")]],('dds/busybox',0o100755,Path('work/busybox').read_bytes()),('dds/sh',0o120777,b'busybox'),('dds/control',0o100755,Path('work/control').read_bytes()),('dds/modules',0o100644,modules()),('init',0o100755,Path('loader/init').read_bytes()),('TRAILER!!!',0,b'')]:
  entries.append((n,[0x100000+len(entries),m,0,0,1,0,len(d),0,0,0,0,0,0],d))
 raw=archive(entries)
 assert len(list(unpack(raw)))==len(entries)-1
 repack('init_boot',run('lz4','-l','-12','-c',data=raw),12)
 Path('out/dds.cpio.gz').write_bytes(gzip.compress(run('lz4','-dc','work/ram0')+raw,compresslevel=3,mtime=0))
if __name__=='__main__':
 ramdisk()
 if Path('out/Image').exists():repack('boot',Path('out/Image').read_bytes(),8)
