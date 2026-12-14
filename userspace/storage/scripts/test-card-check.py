"""Verify SD checks using an emulated SDHCI card only, never a host device."""
from pathlib import Path
import gzip, shutil, stat, struct, subprocess, tempfile
from pack import archive

folder=Path('work/exfat')
image=folder/'card.raw'
assert stat.S_ISREG(image.lstat().st_mode) and image.stat().st_size==5*1024**3
guest=b'''#!/dds/sh
export PATH=/dds
/dds/busybox --install -s /dds
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
exec >/dev/console 2>&1
trap 'poweroff -f' EXIT
set -e
insmod /dds/cqhci.ko
insmod /dds/sdhci-pci.ko
for n in $(seq 1 50); do [ -b /dev/mmcblk0p1 ] && break; sleep .1; done
test -b /dev/mmcblk0p1
mount -t ext4 -o ro,noload /dev/vda1 /mnt
mount -t tmpfs tmpfs /mnt/run
mount --bind /dev /mnt/dev
mount --bind /sys /mnt/sys
mount --bind /proc /mnt/proc
cmp /dds/check-card.sh /mnt/usr/local/sbin/dds-check-card
export PATH=/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin:/dds
before=$(awk '{print $7}' /sys/class/block/mmcblk0/stat)
rc=0
chroot /mnt /usr/local/sbin/dds-check-card /dev/mmcblk0p1 || rc=$?
echo "DDS_CHECK_RC=$rc"
test "$before" = "$(awk '{print $7}' /sys/class/block/mmcblk0/stat)"
echo DDS_ZERO_WRITES
'''
files=[('init',guest),('dds/check-card.sh',Path('scripts/check-card.sh').read_bytes())]
files.extend(('dds/'+n,Path('work',n).read_bytes()) for n in ('cqhci.ko','sdhci-pci.ko'))
files.append(('TRAILER!!!',b''))
entries=[(n,[0x221000+i,0o100755,0,0,1,0,len(b),0,0,0,0,0,0],b) for i,(n,b) in enumerate(files)]
with tempfile.TemporaryDirectory(dir=folder) as tmp:
    rd=Path(tmp)/'init.gz'
    rd.write_bytes(Path('out/dds.cpio.gz').read_bytes()+gzip.compress(archive(entries)))
    disk=Path(tmp)/'sd.raw'
    with disk.open('xb') as dst,image.open('rb') as src:
        dst.truncate(8*1024**3)
        dst.seek(446)
        dst.write(struct.pack('<B3sB3sII',0,b'\0'*3,7,b'\0'*3,2048,image.stat().st_size//512))
        dst.seek(510)
        dst.write(b'\x55\xaa')
        dst.seek(1048576)
        shutil.copyfileobj(src,dst,4*1024**2)
    # The only file on our synthetic exFAT fixture is dds-root.ext4.
    # Locate its primary superblock by its label, geometry and magic.
    with disk.open('rb') as f:
        start=f.read(64*1024*1024)
    candidates=[]
    pos=0
    while True:
        pos=start.find(b'DDS_ROOT\0',pos+1)
        if pos<0: break
        sb=pos-120
        if sb%4096==1024 and start[sb+56:sb+58]==b'\x53\xef':
            candidates.append(sb)
    assert len(candidates)==1
    def crc32c(buf):
        v=0xffffffff
        for byte in buf:
            v^=byte
            for _ in range(8):
                v=(v>>1)^(0x82f63b78 if v&1 else 0)
        return struct.pack('<I',v)
    original=start[candidates[0]:candidates[0]+1024]
    assert crc32c(original[:1020])==original[1020:]
    for label,flags,code in [('clean',0,0),('dirty',2,6),('media',4,4),('inner',0,5),('journal',0,5)]:
        with disk.open('r+b') as f:
            f.seek(1048576+106)
            f.write(struct.pack('<H',flags))
            if label=='journal':
                # Set the ext4 journal recovery flag with a valid metadata checksum.
                sb=bytearray(original[:1020])
                sb[96]|=4
                f.seek(candidates[0])
                f.write(sb+crc32c(sb))
            if label=='inner':
                # Corrupt only the disposable copy's superblock checksum.
                f.seek(candidates[0]+1020)
                bad=f.read(1)[0]^1
                f.seek(candidates[0]+1020)
                f.write(bytes([bad]))
        args=['qemu-system-aarch64','-accel','hvf','-machine','virt,gic-version=3','-cpu','host',
              '-m','3072','-smp','2','-nographic','-no-reboot','-net','none','-monitor','none',
              '-kernel','out/Image','-initrd',str(rd),'-append','console=ttyAMA0 loglevel=5',
              '-drive','file=out/dds-sd.img,format=raw,if=none,id=root,readonly=on','-device','virtio-blk-device,drive=root',
              '-drive',f'file={disk},format=raw,if=none,id=card,snapshot=on','-device','sdhci-pci','-device','sd-card,drive=card']
        log=folder/f'card-check-{label}.log'
        with log.open('wb') as out:
            subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,timeout=90,check=True)
        data=log.read_text(errors='replace')
        print(label,data[-380:],flush=True)
        assert f'DDS_CHECK_RC={code}' in data and 'DDS_ZERO_WRITES' in data
        assert ('DDS_ROOT ext4 read-only check passed' in data)==(code in (0,6))
        if label=='journal': assert 'journal replay' in data or 'journal recovery' in data
