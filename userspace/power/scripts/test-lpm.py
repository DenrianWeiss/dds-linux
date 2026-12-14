"""Exercise the vendor cpuidle callbacks in an isolated 8-CPU QEMU HVF guest."""
import gzip
from pathlib import Path
import subprocess
import tempfile
from pack import archive

guest = b"""#!/dds/sh
export PATH=/dds
/dds/busybox --install -s /dds
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs devtmpfs /dev
exec >/dev/console 2>&1
trap 'poweroff -f' EXIT
set -e
sh /trial --vm-test
test "$(cat /sys/devices/system/cpu/cpuidle/current_governor)" = menu
echo LPM_OK
"""
entries = [('init',guest),('trial',Path('scripts/dds-lpm-trial.sh').read_bytes()),('TRAILER!!!',b'')]
extra = archive([(n,[0x210000+i,0o100755,0,0,1,0,len(d),0,0,0,0,0,0],d)
                 for i,(n,d) in enumerate(entries)])
args = ['qemu-system-aarch64','-accel','hvf','-cpu','host','-m','4096','-smp','8',
        '-nographic','-no-reboot','-net','none','-monitor','none']
machine = 'virt,gic-version=3'
with tempfile.TemporaryDirectory() as tmp:
    rd = Path(tmp)/'initrd.gz'
    dt = Path(tmp)/'virt.dtb'
    rd.write_bytes(Path('out/dds.cpio.gz').read_bytes()+gzip.compress(extra))
    subprocess.run(args+['-machine',machine+',dumpdtb='+str(dt)],check=True,timeout=10)
    def put(kind,*props):
        subprocess.run(['fdtput',kind,dt,*props],check=True)
    node = '/cpus/idle-states'
    put('-c',node)
    put('-ts',node,'entry-method','psci')
    state = node+'/test'
    put('-c',state)
    put('-ts',state,'compatible','arm,idle-state')
    for name in ('entry-latency-us','exit-latency-us','min-residency-us'):
        put('-ti',state,name,'100')
    put('-tx',state,'phandle','101')
    put('-tx',state,'arm,psci-suspend-param','1')
    for i in range(8):
        put('-tx',f'/cpus/cpu@{i}','cpu-idle-states','101')
    with open('work/lpm-test.log','wb') as log:
        subprocess.run(args+['-machine',machine,'-dtb',dt,'-kernel','out/Image','-initrd',rd,
                       '-append','console=ttyAMA0 loglevel=6 panic=1'],check=True,
                       stdout=log,stderr=subprocess.STDOUT,timeout=40)

text = Path('work/lpm-test.log').read_text(errors='replace')
assert 'LPM_OK' in text and 'restored menu' in text and 'Power down' in text
assert not any(s in text for s in ('Kernel panic','CFI failure','BUG:', 'WARNING: CPU'))
def counters(section):
    return {k:(int(n),int(r)) for k,n,r,t in
            (line.split() for line in section.splitlines() if line.startswith('cpu'))}
before,after = map(counters,text.split('sleep_disabled=0 begin')[1].split('qcom-cpu-lpm end'))
assert before.keys()==after.keys()=={f'cpu{i}/cpuidle/state1/usage' for i in range(8)}
assert all(after[k][0]>n and after[k][1]==r for k,(n,r) in before.items())
print('PASS qcom-cpu-lpm, all 8 simulated CPUs entered state1, no new rejections, menu restored')
