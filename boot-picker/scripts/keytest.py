from pack import archive
import gzip,subprocess,os
from pathlib import Path
src=Path('loader/init').read_bytes().split(b'exec </dev/null')[0]+b'exec >/dev/console 2>&1\n/dds/testkeys\npoweroff -f\n'
items=[('init',src),('dds/testkeys',Path('work/testkeys').read_bytes()),('TRAILER!!!',b'')]
data=archive([(n,[0x220000+i,0o100755,0,0,1,0,len(d),0,0,0,0,0,0],d) for i,(n,d) in enumerate(items)])
rd=Path('work/keytest.gz')
rd.write_bytes(Path('out/dds.cpio.gz').read_bytes()+gzip.compress(data))
res=subprocess.run(['bash','scripts/qemu.sh','menu'],env={**os.environ,'INITRD':str(rd),'DISK':'work/no-disk'},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=40)
Path('work/keytest.log').write_bytes(res.stdout)
for marker in [b'DDS tile 0 confirmed',b'DDS tile 1 confirmed',b'DDS tile 2 confirmed',b'DDS: USB tile armed',b'DDS tile 3 confirmed',b'DDS tile 4 confirmed',b'DDS tile 5 confirmed',b'DDS key test 1 passed',b'DDS key test 2 passed',b'both volume keys, waiting 90s']:
 assert marker in res.stdout,marker
 print(marker)
