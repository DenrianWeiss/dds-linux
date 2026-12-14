#!/usr/bin/python3
"""Exercise the real Xfce window manager on a disposable GTK window."""
import subprocess
import sys
import time
import gi
gi.require_version('Gtk','3.0')
gi.require_version('GdkX11','3.0')
from gi.repository import Gtk, GdkX11

def pump(seconds):
    end = time.monotonic()+seconds
    while time.monotonic()<end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.01)

win = Gtk.Window(title='DDS · 双屏移动测试')
win.set_default_size(500,320)
win.move(270,140)
win.add(Gtk.Label(label='上屏 ↔ 下屏'))
win.show_all()
win.present()
pump(.5)
xid = str(win.get_window().get_xid())
try:
    for mode in ['normal','maximize','fullscreen','wide']:
        if mode=='wide':
            win.resize(1100,450)
        elif mode!='normal':
            getattr(win,mode)()
        pump(.4)
        for lower in [True,False]:
            proc=subprocess.Popen([sys.argv[1] if len(sys.argv)>1 else 'dds-move',xid])
            while proc.poll() is None:
                pump(.04)
            pump(.35)
            rect=win.get_window().get_frame_extents()
            print(mode,proc.returncode,rect.x,rect.y,rect.width,rect.height,flush=True)
            assert proc.returncode==0
            assert (rect.y+rect.height/2>=720)==lower
            assert rect.x>=(120 if lower else 0) and rect.x+rect.width<=(1080 if lower else 1200)
            assert rect.y>=(720 if lower else 0) and rect.y+rect.height<=(1440 if lower else 720)
            assert win.is_maximized()==(mode=='maximize')
            assert bool(win.get_window().get_state() & gi.repository.Gdk.WindowState.FULLSCREEN)==(mode=='fullscreen')
        win.unfullscreen()
        win.unmaximize()
        pump(.3)
finally:
    win.destroy()
