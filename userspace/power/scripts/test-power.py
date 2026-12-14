"""Run the upstream test_power driver only in a disposable QEMU snapshot."""
from pathlib import Path
import subprocess, gzip
from pack import archive

fixture=r'''
    insmod /dds/test_power.ko ac_online=off usb_online=off battery_status=discharging battery_capacity=60
    cd /mnt
    cat >usr/local/sbin/power-check <<'END'
#!/bin/bash
set -eu
export LC_ALL=C
user() {
    runuser -u dds -- env HOME=/home/dds DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus "$@"
}
for i in {1..100}; do
    pgrep -f '^(/usr/bin/)?xfce4-power-manager' >/dev/null && break
    sleep .5
done
sleep 6
show() {
    upower -i /org/freedesktop/UPower/devices/DisplayDevice |grep -E 'percentage|state:|warning-level'
}
show
user busctl --user call org.freedesktop.Notifications /org/freedesktop/Notifications org.freedesktop.Notifications GetServerInformation
user timeout 30 dbus-monitor --session "interface='org.freedesktop.Notifications',member='Notify'" >/tmp/power-monitor &
sleep 1
for p in 19 9 4; do
    echo "$p" >/sys/module/test_power/parameters/battery_capacity
    sleep 2
    show
    user xwininfo -root -tree |grep -i notify || true
    sleep 2
done
head -55 /tmp/power-monitor
grep -q 'member=Notify' /tmp/power-monitor && echo DDS_NOTIFY_OK
END
    chmod +x usr/local/sbin/power-check
    cat >etc/systemd/system/dds-power-check.service <<'END'
[Unit]
After=display-manager.service
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/power-check
ExecStopPost=/usr/bin/systemctl poweroff --no-block
StandardOutput=journal+console
StandardError=journal+console
END
    ln -s ../dds-power-check.service etc/systemd/system/multi-user.target.wants/dds-power-check.service
    cd /
'''
hook='    echo "DDS: switching to $1"'
init=Path('loader/init').read_text()
assert init.count(hook)==1
files=[('init',init.replace(hook,hook+fixture).encode()),('dds/test_power.ko',Path('work/test_power.ko').read_bytes()),('TRAILER!!!',b'')]
entries=[(name,[0x215000+i,0o100755,0,0,1,0,len(data),0,0,0,0,0,0],data) for i,(name,data) in enumerate(files)]
path=Path('work/power.gz')
path.write_bytes(Path('out/dds.cpio.gz').read_bytes()+gzip.compress(archive(entries)))
args=['qemu-system-aarch64','-accel','hvf','-machine','virt,gic-version=3','-cpu','host',
      '-m','4096','-smp','2','-nographic','-no-reboot','-net','none','-monitor','none',
      '-kernel','out/Image','-initrd',str(path),'-append','console=ttyAMA0 loglevel=6 dds.test=l rw',
      '-drive','file=out/dds-sd.img,format=raw,if=none,id=sd,snapshot=on','-device','virtio-blk-device,drive=sd']
log=Path('work/power.log')
with log.open('wb') as out:
    subprocess.run(args,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=140)
data=log.read_text(errors='replace')
import re
assert re.findall(r'warning-level:\s+(\w+)',data)==['none','low','low','critical']
assert re.findall(r'percentage:\s+(\d+)%',data)==['60','19','9','4']
assert 'DDS_NOTIFY_OK' in data and data.count('member=Notify') >= 2
assert data.count('string "xfce4-power-manager"') >= 2
assert 'battery-level-20-symbolic' in data and 'battery-level-10-symbolic' in data
assert re.search(r'Xfce4-notifyd.*? [1-9]\d{2,}x\d+',data)
print('QEMU battery warning and notification OK')
