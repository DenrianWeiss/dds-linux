"""Use a QEMU snapshot and an expendable lab NTFS disk. No host USB passthrough."""
from pathlib import Path
import gzip,json,os,socket,subprocess,tempfile,time
from pack import archive

guest=r'''#!/bin/bash
set -eu -o pipefail
exec >/tmp/dds-dock-log 2>&1
trap 'touch /tmp/dds-dock-end' EXIT
as_user() { "$@"; }
loginctl show-session "$XDG_SESSION_ID" -p Active -p Seat
for i in {1..30}; do
    if as_user xrandr --current 2>/dev/null | grep -q "DUMMY1 connected 960x720+120+720"; then break; fi
    sleep .5
done
sleep 5
if ! as_user xrandr --current|sed -n "1,8p"; then
    tail -24 /var/log/lightdm/lightdm.log
    tail -24 /var/log/Xorg.0.log
    tail -12 /var/log/lightdm/x-0.log
    cat /etc/dds-layout.json
    exit 1
fi
if ! xrandr --current|grep -E "^ +1920x1080 " >/dev/null; then
as_user xrandr --newmode 1920x1080 148.50 1920 2008 2052 2200 1080 1084 1089 1125 +hsync +vsync
fi
as_user xrandr --addmode DUMMY2 1920x1080
as_user xrandr --output DUMMY2 --mode 1920x1080 --pos 0x0
as_user dds-layout --external extend
sleep 1
as_user xrandr --current |grep ' connected'
as_user xrandr --current |grep -q 'DUMMY2 connected 1920x1080+1200+0'
as_user xrandr --current |grep -q 'current 3120 x 1440'
as_user dds-layout --external off
sleep 1
as_user xrandr --current |grep ' connected'
as_user xrandr --current |grep -q 'current 1200 x 1440'
as_user xrandr --current |grep -q 'DUMMY1 connected 960x720+120+720'
echo DDS_DOCK_DISPLAY_OK
echo DDS_DOCK_ATTACH
for i in {1..60}; do
    [ -e /dev/disk/by-label/DDSTEST ] && as_user xinput list |grep -qi 'QEMU USB Mouse' && break
    sleep .25
done
lsusb
as_user xinput list |grep -i 'QEMU USB Mouse'
disk=$(readlink -f /dev/disk/by-label/DDSTEST)
test -b "$disk"
udevadm info --query=property --name="$disk" |grep -E '^ID_(FS_TYPE=ntfs|BUS=usb)'
for pass in 1 2; do
    as_user udisksctl mount --no-user-interaction -b "$disk"
    path=$(findmnt -n -o TARGET -S "$disk")
    test -n "$path"
    if [ "$pass" = 1 ]; then
        as_user sh -ec 'echo dds-proof >"$1/dds-check.txt"' _ "$path"
    else
        test "$(as_user cat "$path/dds-check.txt")" = dds-proof
    fi
    as_user udisksctl unmount --no-user-interaction -b "$disk"
done
echo DDS_DOCK_REMOVE
for i in {1..60}; do
    if ! [ -b "$disk" ] && ! as_user xinput list|grep -qi 'QEMU USB Mouse'; then
        echo DDS_DOCK_OTG_OK
        exit 0
    fi
    sleep .25
done
exit 1
'''
fixture=r'''
    cd /mnt
    sed -i 's/Virtual 1440 1600/Virtual 4096 2160/;s/VideoRam 16384/VideoRam 65536/' usr/local/sbin/dds-hardware
    sed -i '1a\  "external": "DUMMY2",' etc/dds-layout.json
    cat >usr/local/sbin/dock-test <<'GUEST'
SCRIPT
GUEST
    chmod 755 usr/local/sbin/dock-test
    cat >etc/xdg/autostart/dock-test.desktop <<'START'
[Desktop Entry]
Type=Application
Name=Dock check
Exec=/usr/local/sbin/dock-test
START
    cat >usr/local/sbin/observe-dock <<'OBSERVER'
#!/bin/bash
for i in {1..160}; do
    if [ -e /tmp/dds-dock-log ]; then
        tail -n +1 -f -s 0.1 /tmp/dds-dock-log &
        watcher=$!
        while [ ! -e /tmp/dds-dock-end ]; do sleep .25; done
        sleep .4
        kill "$watcher"
        exit 0
    fi
    sleep .25
done
exit 1
OBSERVER
    chmod 755 usr/local/sbin/observe-dock
    cat >etc/systemd/system/dds-test-dock.service <<'UNIT'
[Unit]
After=display-manager.service
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/observe-dock
StandardOutput=journal+console
StandardError=journal+console
ExecStopPost=/usr/bin/systemctl poweroff --no-block
UNIT
    ln -s ../dds-test-dock.service etc/systemd/system/multi-user.target.wants/dds-test-dock.service
    cd /
'''.replace('SCRIPT',guest)
init=Path('loader/init').read_text()
hook='    echo "DDS: switching to $1"'
assert init.count(hook)==1
modified=init.replace(hook,hook+fixture).encode()
entries=[(name,[0x211000+i,0o100755,0,0,1,0,len(data),0,0,0,0,0,0],data)
         for i,(name,data) in enumerate([('init',modified),('TRAILER!!!',b'')])]
path=Path('work/dock.gz')
path.write_bytes(Path('out/dds.cpio.gz').read_bytes()+gzip.compress(archive(entries)))
disk=Path('work/otg-test.raw')
assert disk.is_file() and disk.stat().st_size==64*1024**2
with tempfile.TemporaryDirectory(dir='/tmp') as d:
    qmp=d+'/qmp'
    args=['qemu-system-aarch64','-accel','hvf','-machine','virt,gic-version=3','-cpu','host',
          '-m','4096','-smp','2','-nographic','-no-reboot','-net','none','-monitor','none',
          '-kernel','out/Image','-initrd',str(path),'-append','console=ttyAMA0 loglevel=6 dds.test=l rw',
          '-drive','file=out/dds-sd.img,format=raw,if=none,id=sd,snapshot=on','-device','virtio-blk-device,drive=sd',
          '-device','qemu-xhci,id=xhci','-drive',f'file={disk},format=raw,if=none,id=usbdisk,snapshot=on',
          '-qmp',f'unix:{qmp},server=on,wait=off']
    log=Path('work/dock.log')
    with log.open('wb') as out:
        vm=subprocess.Popen(args,stdout=out,stderr=subprocess.STDOUT)
        try:
            start=time.monotonic()
            def wait(mark):
                while mark not in log.read_bytes():
                    if vm.poll() is not None or time.monotonic()-start>110: raise RuntimeError(mark)
                    time.sleep(.15)
            wait(b'DDS_DOCK_ATTACH')
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
                sock.settimeout(5)
                sock.connect(qmp)
                f=sock.makefile('rb')
                assert 'QMP' in json.loads(f.readline())
                def command(cmd,**args):
                    sock.sendall(json.dumps(dict(execute=cmd,arguments=args)).encode()+b'\n')
                    while True:
                        reply=json.loads(f.readline())
                        if 'event' not in reply: break
                    assert 'return' in reply,reply
                command('qmp_capabilities')
                command('device_add',driver='usb-mouse',id='mouse',bus='xhci.0')
                command('device_add',driver='usb-storage',id='storage',bus='xhci.0',drive='usbdisk',removable=True)
                wait(b'DDS_DOCK_REMOVE')
                command('device_del',id='storage')
                command('device_del',id='mouse')
                wait(b'DDS_DOCK_OTG_OK')
                assert vm.wait(timeout=20)==0
            print('Third display enable/disable and USB HID, NTFS hotplug OK')
        finally:
            if vm.poll() is None:
                vm.terminate()
                vm.wait(timeout=10)
