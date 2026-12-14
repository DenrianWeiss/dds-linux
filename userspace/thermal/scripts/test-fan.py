"""Test the installed touch editor and bounded config parser."""
import runpy,sys,tempfile,os
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,GLib,Gdk
fan=runpy.run_path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/sbin/dds-fan')
read=fan['settings']
base=fan['baseline']
assert os.access(read.__globals__['config'],os.W_OK)
with tempfile.TemporaryDirectory() as d:
    cfg=Path(d)/'test'
    read.__globals__['config']=cfg
    for data in (b'',b'0 0',b'0 '*38+b' '*256,b'5 '+b'0 '*37,b'1 -1 '+b'0 '*36,b'1 101 '+b'0 '*36,b'\xff'):
        cfg.write_bytes(data)
        assert read()==base
    for stage in range(3):
        done=[]
        def check():
            win=next(w for w in Gtk.Window.list_toplevels() if w.get_visible() and '风扇曲线' in (w.get_title() or ''))
            try:
                x,y=win.get_position()
                w,h=win.get_size()
                print('curve',x,y,w,h,flush=True)
                assert 120<=x and x+w<=1080 and 720<=y and y+h<=1440
                rows=win.get_child().get_children()
                modes=rows[0].get_children()
                bars=[c.get_children()[0] for c in rows[2].get_children()]
                reset,cancel,save=rows[-1].get_children()
                assert modes[[0,2,4][stage]].get_active()
                if stage==0:
                    for i in range(1,4):
                        modes[i].clicked()
                        assert [s.get_value() for s in bars]==list(fan['defaults'][i-1])
                        bars[1].set_value(37)
                        reset.clicked()
                        assert bars[1].get_value()==fan['defaults'][i-1][1]
                    modes[2].clicked()
                    bars[1].set_value(32)
                    save.clicked()
                    assert read()[15]==32
                elif stage==1:
                    assert bars[1].get_value()==32
                    modes[4].clicked()
                    rows[3].set_value(42)
                    save.clicked()
                    assert read()[:2]==(4,42)
                else:
                    modes[0].clicked()
                    cancel.clicked()
                    assert read()[:2]==(4,42)
                done.append(True)
            finally:
                win.close()
            return False
        GLib.timeout_add(600,check)
        fan['editor']()
        assert done
print('DDS_FAN_EDITOR_OK')
