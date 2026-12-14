"""Offline tests only, no writes to the actual battery or LED devices."""
from pathlib import Path
from tempfile import TemporaryDirectory
import runpy

charge=runpy.run_path('desktop/dds-charge')
target,apply=charge['target'],charge['apply']
with TemporaryDirectory() as tmp:
    root=Path(tmp)
    for name in ('usb','battery','blue','green','red','ucsi-source-psy'):
        (root/name).mkdir()
    for name in ('blue','green','red'):
        (root/name/'brightness').write_text('0')
        (root/name/'trigger').write_text('[none] timer')
    owned={}
    (root/'ucsi-source-psy/online').write_text('1')
    assert target(root)==(0,0)
    (root/'usb/online').write_text('1')
    assert target(root) is None
    for level,status,expected in [(89,'Charging',(1,0)),(90,'Charging',(1,10)),
                                  (0,'Full',(1,10)),(101,'Unknown',None),
                                  (99,'Not charging',(1,10))]:
        (root/'battery/capacity').write_text(str(level))
        (root/'battery/status').write_text(status)
        assert target(root)==expected
        if expected:
            apply(root,expected,owned)
            assert tuple(int((root/name/'brightness').read_text()) for name in ('blue','green'))==expected
    (root/'usb/online').write_text('0')
    apply(root,target(root),owned)
    assert owned=={'blue':0,'green':0}
    (root/'blue/trigger').write_text('none [timer]')
    (root/'green/brightness').write_text('25')
    apply(root,(1,10),owned)
    assert not owned and (root/'green/brightness').read_text()=='25'
    assert (root/'red/brightness').read_text()=='0'
print('DDS power source, vendor 90% threshold, unplug and LED ownership OK')
