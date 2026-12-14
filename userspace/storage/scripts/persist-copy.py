"""Extract a temporary copy of the local firmware persist partition."""
from pathlib import Path
import subprocess,sys,json
root=Path('RG-DDS-firmware-20261212')
m=json.loads((root/'manifest.json').read_text())
part=next(p for p in m['gpt_partitions']['0'] if p['name']=='persist')
z=subprocess.Popen(['zstd','-dc',root/'lun0-prefix.img.zst'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
z.stdout.read(part['first_sector']*m['sector_bytes'])
n=(part['last_sector']-part['first_sector']+1)*m['sector_bytes']
b=z.stdout.read(n)
assert len(b)==n
Path(sys.argv[1]).write_bytes(b)
z.stdout.close()
z.wait()
