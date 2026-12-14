"""Exercise the built init_boot CDC ACM menu through a Linux dummy USB bus.
Only the test initrd gets the loopback controller and simulated host.
"""
import struct,os,subprocess,sys,gzip
from pathlib import Path
from pack import unpack,archive,run,align
b=Path('out/init_boot.img').read_bytes()
base=run('lz4','-dc',data=b[4096:4096+struct.unpack_from('<I',b,12)[0]])
entries=list(unpack(base))
src=next(d for n,h,d in entries if n=='init')
start=src.index(b'else\n    while read')
end=src.index(b'    mount -t configfs',start)
setup=b'''    vm=no
    insmod /dds/cqhci.ko || poweroff -f
    insmod /dds/sdhci-pci.ko || poweroff -f
    insmod /dds/dummy_hcd.ko || poweroff -f
    insmod /dds/cdc-acm.ko || poweroff -f
    (
        for i in $(seq 1 60); do
            [ -c /dev/ttyACM0 ] && break
            sleep 0.1
        done
        exec 5<>/dev/ttyACM0
        stty raw -echo <&5
        read -r prompt <&5
        echo "HOST RX: $prompt" >/dev/console
        case "$prompt" in
            *"[l] Linux"*) printf '\\r%s\\r' l >&5 ;;
        esac
        while read -r ack <&5; do
            echo "HOST ACK: $ack" >/dev/console
            case "$ack" in *"DDS OK "*) break;; esac
        done
    ) &
'''
install='--install' in sys.argv
fast='--virtio' in sys.argv and install
small='--small' in sys.argv and install
root=install or '--root' in sys.argv
env={'SDHCI':'1'}
name='usbtest'
if root:
 import hashlib,shutil
 name='uploadtest'
 payload=Path('out/dds-root.ext4.zst')
 if small: payload=Path('work/minimal.zst')
 disk=Path('work/mini-stream.raw' if small else 'work/virt-stream.raw' if fast else 'work/install-stream.raw' if install else 'work/upload-test.raw')
 if install:
  name='mini-install' if small else 'virt-install' if fast else 'installtest'
  sha=hashlib.sha256()
  with payload.open('rb') as srcfile,disk.open('wb') as out:
   while chunk:=srcfile.read(262144):
    sha.update(chunk)
    out.write(struct.pack('>I',len(chunk))+chunk)
   out.write(bytes(4)+sha.hexdigest().encode())
 else:shutil.copyfile(payload,disk)
 size=disk.stat().st_size
 with disk.open('r+b') as f:
  digest=hashlib.file_digest(f,'sha256').hexdigest()
  f.truncate((size+511)//512*512)
 env={'SDHCI':'0','MEMORY':'6144','DISK':str(disk)}
 setup=setup.replace(b" l >&5",b" u >&5").replace(b'    ) &',f"""
        printf 'DDS1 {size} {digest}\\n' >&5
        read -r ack <&5
        echo "HOST ACK: $ack" >/dev/console
        head -c {size} /dev/vda >&5
        read -r ack <&5
        echo "HOST ACK: $ack" >/dev/console
    ) &""".encode())
if install:
 env['DDS_TEST_CARD']='virtio' if fast else '1'
 setup=setup.replace(b' u >&5',b' s >&5').replace(f'DDS1 {size} {digest}'.encode(),b'DDS2')
 setup=setup.replace(b'    ) &',b'''        while read -r ack <&5; do
            echo "HOST ACK: $ack" >/dev/console
            case "$ack" in *"DDS SD OK"*|*"DDS ERROR"*) break;;esac
        done
    ) &''')
src=src[:start]+setup+src[end:]
src=src.replace(b'    for i in 1 2 3 4 5 6 7 8; do',b'    for i in 1; do')
src=src.replace(b'    umount /dds/config 2>/dev/null',b'''    [ ! -d "$usb" ] && echo "USB gadget removed"
    umount /dds/config 2>/dev/null''')
extra=[]
# Virtio test substitutes only the virtual card path and SD type check.
if fast:
 src=src.replace(b"devices='/dev/mmcblk*p*'",b"devices='/dev/vdb1'").replace(b'if [ "$vm" = no ]; then',b'if false; then')
 script=Path('loader/install').read_bytes().replace(b'/dev/mmcblk*p*',b'/dev/vdb1').replace(b'[ "$(cat /sys/block/${id%p*}/device/type)" = SD ] || continue',b':')
 extra.append(('dds/install',[0x211234,0o100644,0,0,1,0,len(script),0,0,0,0,0,0],script))
for n,data in ([('dds/control',Path('work/approve').read_bytes())] if install else [])+[('init',src),('dds/dummy_hcd.ko',Path('work/dummy_hcd.ko').read_bytes()),('dds/cdc-acm.ko',Path('work/cdc-acm.ko').read_bytes()),('dds/cqhci.ko',Path('work/cqhci.ko').read_bytes()),('dds/sdhci-pci.ko',Path('work/sdhci-pci.ko').read_bytes()),('TRAILER!!!',b'')]:
 extra.append((n,[0x200000+len(extra),0o100755,0,0,1,0,len(data),0,0,0,0,0,0],data))
img=Path(f'work/{name}.gz')
img.write_bytes(gzip.compress(run('lz4','-dc','work/ram0')+base+archive(extra),compresslevel=2,mtime=0))
log=Path(f'work/{name}.log')
with log.open('wb') as f:
 proc=subprocess.Popen(['bash','scripts/qemu.sh','menu'],stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'INITRD':str(img),**env})
 try:
  for _ in range(2000 if install else 600):
   try:
    proc.wait(timeout=1)
    break
   except subprocess.TimeoutExpired:
    if (b'MINI_BOOT_OK' if small else b'rg-dds login:') in log.read_bytes():
     proc.terminate()
     proc.wait(timeout=5)
     break
  else: raise subprocess.TimeoutExpired('qemu',150)
 except subprocess.TimeoutExpired:
  proc.terminate()
  proc.wait(timeout=5)
text=log.read_text(errors='replace')
for line in text.splitlines():
 if any(t in line for t in ['mmc','sdhci','DDS:', 'HOST RX:', 'HOST ACK:', 'ttyACM','USB gadget','dummy_hcd','failed','panic','error']):print(line)
for s in (['HOST ACK: DDS OK usb-sd','HOST ACK: DDS CONFIRM SD','HOST ACK: DDS SD OK','DDS: persistent /dev/'+('vdb1' if fast else 'mmcblk0p1')+'/dds-kde.ext4','MINI_BOOT_OK' if small else 'rg-dds login:'] if install else ['HOST ACK: DDS OK usb','HOST ACK: DDS READY','HOST ACK: DDS VERIFIED rootfs','DDS: selection 4','DDS: switching to /dev/loop','rg-dds login:'] if root else ['ttyACM0','HOST RX: DDS  [a] Android','HOST ACK: DDS OK linux','DDS: selection 1','USB gadget removed','DDS: switching to /dev/mmcblk0p1','graphical.target','rg-dds login:']):
 if s not in text:sys.exit('missing '+s)
