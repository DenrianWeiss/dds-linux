"""Keep the GPIO 136 key available. The DDS lid switch is gpio-keys GPIO 152."""
from pathlib import Path
import json,sys
root=Path(sys.argv[1]).resolve()
if root not in (Path('/android/sensors'),Path('/rootfs/opt/dds-sensors'),Path('/opt/dds-sensors')):
    raise ValueError('expected the DDS private sensor runtime')
name='palawan_bu52053nvx_0.json'
folder=root/'mnt/vendor/persist/sensors/registry/registry'
profile=folder/(name+'.bu52053nvx_0_platform.config')
stash=root/'disabled-dds'
stash.mkdir(mode=0o700,exist_ok=True)
config=json.loads((profile if profile.is_file() else stash/profile.name).read_text())
assert config['bu52053nvx_0_platform.config']['dri_irq_num']['data']=='136'
files=[root/'vendor/etc/sensors/config'/name,*folder.glob(name+'.*')]
for f in files:
    if not f.exists():
        if not (stash/f.name).is_file(): raise FileNotFoundError(f)
        continue
    if f.is_symlink() or not f.is_file(): raise ValueError(str(f))
    if (stash/f.name).exists() and (stash/f.name).read_bytes()!=f.read_bytes():
        raise ValueError('existing saved profile differs')
    f.replace(stash/f.name)
print('Isolated DDS GPIO 136 sensor conflict:',len(list(stash.glob(name+'*'))),'files')
