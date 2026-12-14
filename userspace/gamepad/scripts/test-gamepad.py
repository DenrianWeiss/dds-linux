"""Test touch controls against temporary settings without grabbing a controller."""
import runpy,sys,tempfile,os
from pathlib import Path
m=runpy.run_path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin/dds-gamepad')
Gtk=m['Gtk']
from gi.repository import GLib
assert os.access(m['config'],os.W_OK)
with tempfile.TemporaryDirectory() as d:
    cfg=Path(d)/'tuning'
    m['read'].__globals__['config']=cfg
    for text in ('','1 2 3','-1 0 100 100 0 0 1 0 15','40 40 100 100 0 1 1 15 16','x'*200):
        cfg.write_text(text)
        assert m['read']()==m['default']
    for stage in range(2):
        app=Gtk.Application(application_id='org.dds.TestGamepad'+str(stage))
        app.connect('activate',m['show'])
        done=[]
        def check():
            win=app.get_active_window()
            try:
                x,y=win.get_position()
                w,h=win.get_size()
                print('gamepad',x,y,w,h)
                assert 120<=x and x+w<=1080 and 720<=y and y+h<=1440
                rows=win.get_child().get_children()
                reset,cancel,save=rows[-1].get_children()
                inv=rows[5].get_children()
                turbo=rows[8].get_children()
                if not stage:
                    rows[2].get_children()[1].set_value(18)
                    rows[4].get_children()[0].set_value(135)
                    inv[2].clicked()
                    for b in rows[6].get_children():b.clicked()
                    for b in turbo[1:3]:b.clicked()
                    rows[7].get_children()[1].set_value(12)
                    save.clicked()
                    assert m['read']()==(0,18,135,100,4,1,0,6,12)
                else:
                    assert inv[2].get_active() and turbo[1].get_active()
                    reset.clicked()
                    save.clicked()
                    assert m['read']()==m['default']
                done.append(True)
            finally:win.close()
            return False
        GLib.timeout_add(550,check)
        app.run([])
        assert done
print('DDS_GAMEPAD_UI_OK')
