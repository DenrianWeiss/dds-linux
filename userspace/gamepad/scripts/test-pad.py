"""Test factory mapping without writing the running joystick controller."""
import runpy, tempfile, json
from pathlib import Path
p=runpy.run_path('desktop/dds-pad')
data=json.loads(Path('work/dds-pad.json').read_text())
right=data['RightJoystick']
assert len(right)==8
with tempfile.TemporaryDirectory() as folder:
    base=Path(folder)
    p['apply'].__globals__['BASE']=base
    keys=['ryuu','ryud','rxrr','rxrl','rydd','rydu','rxll','rxlr','switch_r']
    for name in keys+['switch_l']:
        (base/('jokstick_cal_'+name)).write_text('0')
    p['apply']({'RightJoystick':right})
    assert [int((base/('jokstick_cal_'+key)).read_text()) for key in keys]==right+[1]
    assert (base/'jokstick_cal_switch_l').read_text()=='0'
    for invalid in [right[:6],right[::-1],[0]*8,right[:7]+['0']]:
        try: p['apply']({'RightJoystick':invalid})
        except ValueError: pass
        else: raise AssertionError('invalid calibration accepted')
    assert [int((base/('jokstick_cal_'+key)).read_text()) for key in keys]==right+[1]
print('Joystick calibration and invalid input checks passed')
