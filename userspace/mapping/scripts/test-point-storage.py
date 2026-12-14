"""Validate game profile persistence without an X display or physical input."""
import json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import dds_points as dp

with tempfile.TemporaryDirectory() as folder:
    os.environ['XDG_CONFIG_HOME']=folder
    app='../not-a-path'
    profiles={'默认':{304:[0.,1.]},'alternate':{318:[.9,.8]}}
    dp.write(app,profiles)
    assert dp.read(app)==profiles
    assert dp.profiles(app).parent==Path(folder)/'dds/points'
    assert dp.profiles(app).stat().st_mode&0o077==0
    assert dp.read('other')=={}
    for invalid in ({'':{304:[0,0]}},{'x':{314:[0,0]}},{'x':{304:[1.2,0]}},
                    {'x':{304:[True,0]}},{'x':{304:[float('nan'),0]}},
                    {'x':{304:[1,2,3]}},{'x'*33:{304:[1,1]}}):
        try: dp.write(app,invalid)
        except ValueError: pass
        else: raise AssertionError('invalid profile accepted')
        assert dp.read(app)==profiles
    dp.write(app,{})
    assert dp.read(app)=={}
    for rect in ((0,0,1200,720),(120,720,960,720),(13,17,1,1)):
        x,y,w,h=rect
        assert dp.point(rect,[0,0])==(x,y)
        assert dp.point(rect,[1,1])==(x+w-1,y+h-1)
print('PASS scheme isolation, invalid values, update, delete, edges and private file permissions')
