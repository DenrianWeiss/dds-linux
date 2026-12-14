"""Exercise two independent brightness levels without touching real panels."""
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

module = runpy.run_path(str(Path(__file__).resolve().parents[1]/'desktop/dds-backlight'))
with TemporaryDirectory() as directory:
    paths = [Path(directory)/str(i) for i in (0, 1)]
    for path, value in zip(paths, ('197', '62')):
        path.write_text(value)
    panels = module['Panels'](paths)
    def check(*expected):
        assert tuple(int(p.read_text()) for p in paths) == expected
    for closed, power, expected in [
        (True, False, (0, 0)), (True, True, (0, 0)), (True, False, (0, 0)),
        (False, False, (197, 62)), (False, True, (0, 0)), (False, True, (197, 62)),
        (False, True, (0, 0)), (True, False, (0, 0)), (False, False, (197, 62)),
    ]:
        panels.update(closed, power)
        check(*expected)
    paths[1].write_text('81')
    panels.blank()
    panels.restore()
    check(197, 81)
    with patch('fcntl.ioctl', side_effect=[bytes([1])*8, bytes([2])*8]):
        assert module['lid_closed'](7)
        assert not module['lid_closed'](7)
print('PASS closed boot, power while closed, repeated lid events, reopen, manual blank, distinct levels')

with TemporaryDirectory() as directory:
    control = Path(directory)/'enable'
    marker = Path(directory)/'marker'
    pad = module['Pad'](control, marker)
    for enabled, busy in [(0, False), (1, True), (1, False)]:
        control.write_text(str(enabled))
        with patch.dict(module['Pad'].update.__globals__, pad_busy=lambda: busy):
            pad.update(True)
            pad.update(True)
            assert int(control.read_text()) == (enabled if busy else 0)
            assert marker.exists() == bool(enabled and not busy)
            module['Pad'](control, marker).update(False)
            assert int(control.read_text()) == enabled and not marker.exists()
print('PASS idle polling pause, busy and disabled preservation, restart recovery')
