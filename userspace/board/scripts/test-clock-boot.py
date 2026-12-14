"""Check actual Debian boot ordering and clock_settime inside disposable QEMU snapshots."""
from pathlib import Path
import gzip, hashlib, json, os, subprocess
from pack import archive

board=hashlib.sha256(b'dds-rtc-v1/424242').hexdigest()
anchor=json.dumps(dict(board=board,counter=10000,utc=1956528000,source='ntp'))
init=Path('loader/init').read_text()
hook='    echo "DDS: switching to $1"'
assert init.count(hook)==1
fixture=r"""
    # The QEMU guest has PL031 and no Qualcomm SoC data. Substitute only
    # the three read-only sysfs inputs, preserving the clock policy and units.
    cd /mnt
    mkdir -p var/lib/dds-clock etc/dds-test
    echo 'rtc-pm8xxx test' >etc/dds-test/name
    echo 424242 >etc/dds-test/serial_number
    echo 15400 >etc/dds-test/since_epoch
    echo 'ANCHOR' >var/lib/dds-clock/anchor.json
    for f in usr/local/sbin/dds-clock etc/systemd/system/dds-clock*; do
        sed -i 's|/sys/class/rtc/rtc0|/etc/dds-test|g;s|/sys/devices/soc0/serial_number|/etc/dds-test/serial_number|g' "$f" || exit 1
    done
    sed -i '/^\[Service\]/a StandardOutput=journal+console' etc/systemd/system/dds-clock.service
    cat >etc/systemd/system/clock-proof.service <<'UNIT'
[Unit]
After=dds-clock.service
[Service]
Type=oneshot
StandardOutput=journal+console
ExecStart=/usr/bin/python3 -c "import time; print('CLOCKRESULT',int(time.time()))"
ExecStart=/usr/bin/systemctl poweroff --no-block
[Install]
WantedBy=multi-user.target
UNIT
    ln -s ../clock-proof.service etc/systemd/system/multi-user.target.wants/clock-proof.service
    cd /
    MARKER
""".replace('ANCHOR',anchor)
for mode in ['offline','usb']:
    marker='echo "DDS: host clock $(date +%s)" >/dev/kmsg' if mode=='usb' else ':'
    modified=init.replace(hook,hook+fixture.replace('MARKER',marker)).encode()
    entries=[(name,[0x211000+i,0o100755,0,0,1,0,len(data),0,0,0,0,0,0],data)
             for i,(name,data) in enumerate([('init',modified),('TRAILER!!!',b'')])]
    path=Path('work/rtc-'+mode+'.gz')
    path.write_bytes(Path('out/dds.cpio.gz').read_bytes()+gzip.compress(archive(entries)))
    env=dict(os.environ,CPU='host',ACCEL='hvf',INITRD=str(path),DISK='out/dds-sd.img')
    log=Path('work/rtc-'+mode+'.log')
    with log.open('wb') as f:
        subprocess.run(['bash','scripts/qemu.sh','l'],env=env,stdout=f,
                       stderr=subprocess.STDOUT,timeout=90,check=True)
    data=log.read_text(errors='replace')
    lines=[s for s in data.splitlines() if 'CLOCKRESULT ' in s]
    assert lines,log
    utc=int(lines[-1].split('CLOCKRESULT ')[1].split()[0])
    if mode=='offline':
        assert 'DDS clock: restored UTC 1956533400' in data and 1956533400<=utc<1956533500,log
    else:
        assert 'DDS clock: recorded usb UTC' in data and 'DDS clock: restored' not in data,log
    print(mode,utc,'passed',flush=True)
