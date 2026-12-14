"""Exercise the touch panel with simulated KMS readback, never change hardware."""
import runpy,sys,tempfile,subprocess
from pathlib import Path
panel=runpy.run_path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin/dds-night-panel')
Gtk=panel['Gtk']
from gi.repository import GLib
state={'DSI-1':0,'DSI-2':0}
writes=[]
def fake(p,v):
    if v!='status':
        writes.append((p,v))
        if p=='DSI-2' and v==61:raise subprocess.CalledProcessError(11,'dds-night')
        state[p]=v
    return state[p]
env=panel['apply'].__globals__
with tempfile.TemporaryDirectory() as d:
    cfg=Path(d)/'night'
    env.update(config=cfg,invoke=fake)
    app=Gtk.Application(application_id='org.dds.NightTest')
    app.connect('activate',panel['show'])
    done=[]
    def check():
        win=app.get_active_window()
        try:
            x,y=win.get_position()
            w,h=win.get_size()
            print('night',x,y,w,h)
            assert 120<=x and x+w<=1080 and 720<=y and y+h<=1440
            rows=win.get_child().get_children()
            sliders=[r.get_children()[1] for r in rows[1:3]]
            reset,mild,warm=rows[3].get_children()
            cancel,apply=rows[4].get_children()
            for b,n in [(warm,70),(reset,0),(mild,35)]:
                b.clicked()
                assert [s.get_value() for s in sliders]==[n,n]
            assert not writes
            sliders[1].set_value(47)
            apply.clicked()
            assert tuple(state.values())==(35,47) and cfg.read_text().strip()=='35 47'
            try:panel['apply']((58,61))
            except subprocess.CalledProcessError:pass
            else:raise AssertionError()
            assert writes[-4:]==[('DSI-1',58),('DSI-2',61),('DSI-1',35),('DSI-2',47)]
            assert tuple(state.values())==(35,47) and cfg.read_text().strip()=='35 47'
            panel['apply']((0,0))
            assert tuple(state.values())==(0,0)
            done.append(True)
        finally:
            win.close()
        return False
    GLib.timeout_add(600,check)
    app.run([])
    assert done
print('DDS_NIGHT_UI_ROLLBACK_OK')
