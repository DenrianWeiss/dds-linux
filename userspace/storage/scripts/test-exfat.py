"""Create test-only exFAT disk in a VM, then boot the unmodified loader twice."""
from pathlib import Path
import os,subprocess,gzip,sys
from pack import archive
folder=Path('work/exfat')
card=folder/'card.raw'
assert card.stat().st_size==5*1024**3
root=folder/'system.ext4'
subprocess.run(['zstd','-df','out/dds-root.ext4.zst','-o',root],check=True)
init=b"""#!/dds/sh
export PATH=/dds
/dds/busybox --install -s /dds
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
exec >/dev/console 2>&1
for d in vda vdb; do
    case "$(cat /sys/block/$d/size)" in
        10485760) card=/dev/$d;;
        7864320) root=/dev/$d;;
    esac
done
if mount -t exfat "$card" /mnt && dd if="$root" of=/mnt/dds-kde.ext4 bs=1M && sync && umount /mnt; then echo EXFAT_READY; fi
poweroff -f
"""
extra=archive([(n,[0x210000+i,0o100755,0,0,1,0,len(d),0,0,0,0,0,0],d) for i,(n,d) in enumerate([('init',init),('TRAILER!!!',b'')])])
rd=folder/'prep.gz'
rd.write_bytes(Path('out/dds.cpio.gz').read_bytes()+gzip.compress(extra))
accel=os.environ.get('EXFAT_ACCEL','hvf')
assert accel in ('tcg','hvf')
args=['qemu-system-aarch64','-accel',accel,'-machine','virt,gic-version=3','-cpu','max' if accel=='tcg' else 'host','-m','4096','-smp','2','-display','none','-serial','stdio','-no-reboot','-net','none','-monitor','none','-kernel','out/Image','-drive',f'file={card},format=raw,if=none,id=card','-device','virtio-blk-device,drive=card','-append','console=ttyAMA0 loglevel=6 dds.test=l rw']
if '--reuse' not in sys.argv:
 prep=subprocess.run(args+['-initrd',str(rd),'-drive',f'file={root},format=raw,if=none,id=source,readonly=on','-device','virtio-blk-device,drive=source'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=130)
 (folder/'prep.log').write_bytes(prep.stdout)
 assert b'EXFAT_READY' in prep.stdout
def run_guest(attempt,cmd,action):
 import select,time,secrets
 password=Path('work/password').read_bytes().strip()
 token=secrets.token_hex(8).encode()
 deadline=time.monotonic()+180
 output=bytearray()
 params=args+['-initrd','out/dds.cpio.gz','-trace','enable=qemu_system_shutdown_request','-trace','enable=runstate_set']
 with (folder/f'boot{attempt}.trace').open('wb') as trace, subprocess.Popen(
     params,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=trace,bufsize=0) as guest:
  def read():
   if not select.select([guest.stdout],[],[],max(0,deadline-time.monotonic()))[0]:
    raise TimeoutError('DDS guest timed out')
   chunk=os.read(guest.stdout.fileno(),65536)
   output.extend(chunk)
   return bool(chunk)
  def until(marker):
   start=len(output)
   while marker not in output[start:]:
    if not read(): raise RuntimeError(f'guest stopped before {marker!r}, exit {guest.wait()}')
  def send(line):
   guest.stdin.write(line+b'\r')
  try:
   until(b'rg-dds login:')
   assert b'DDS: persistent /dev/vda/dds-kde.ext4' in output
   send(b'dds')
   until(b'Password:')
   send(password)
   until(b'$ ')
   send(b'unset HISTFILE; findmnt -no SOURCE /; '+cmd.encode()+b' && echo TEST-$((6*7))-OK')
   until(b'TEST-42-OK')
   send(b"sudo -S -p 'CHECK-%u-"+token+b"' systemctl "+action.encode())
   until(b'CHECK-dds-'+token)
   send(password)
   while read(): pass
   assert guest.wait(timeout=5)==0
  finally:
   if guest.poll() is None:
    guest.terminate()
    try: guest.wait(timeout=5)
    except subprocess.TimeoutExpired: guest.kill()
   (folder/f'boot{attempt}.log').write_bytes(bytes(output).replace(password,b'[hidden]'))

for attempt in (1,2):
 cmd='echo CARD_SAVED > ~/dds-proof && sync' if attempt==1 else 'test "$(cat ~/dds-proof)" = CARD_SAVED'
 action='reboot' if attempt==1 else 'poweroff'
 run_guest(attempt,cmd,action)
 data=(folder/f'boot{attempt}.log').read_bytes()
 assert ('DDS: exitrd '+action).encode() in data
 assert b'DDS: inner root unmounted' in data and b'DDS: outer exFAT unmounted' in data
 assert b'Volume was not properly unmounted' not in data
 with card.open('rb') as stream:
  stream.seek(106)
  flags=int.from_bytes(stream.read(2),'little')
  assert not flags & 6, f'exFAT dirty or media error flag: {flags:#x}'
 print('exFAT boot',attempt,'persistent data and clean shutdown OK',flush=True)
