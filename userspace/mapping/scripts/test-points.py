"""Use only the test process as a target. XTest clicks require a dummy VM."""
import os, sys, subprocess, tempfile, time, runpy
from types import SimpleNamespace
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Wnck','3.0')
from gi.repository import Gtk,Gdk,Wnck,GLib
if '--window' in sys.argv:
    win=Gtk.Window(title='DDS-POINT-TARGET')
    win.set_decorated(False)
    win.set_default_size(600,400)
    win.move(300,100)
    win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK)
    for name in ('button-press','button-release'):
        win.connect(name+'-event',lambda w,e,n=name:print(n,round(e.x),round(e.y),flush=True) or True)
    win.show_all()
    GLib.timeout_add_seconds(25,lambda:Gtk.main_quit())
    Gtk.main()
    sys.exit()
base=Path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin')
sys.path.insert(0,str(base))
import dds_points as dp
def wait(seconds=.3):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.01)
def run():
    app=Gtk.Application(application_id='org.dds.TestPoints')
    assert app.register(None)
    app.win=Gtk.ApplicationWindow(application=app)
    ed=dp.Editor(app)
    wait()
    assert ed.dialog.get_size()[0]<=910 and ed.dialog.get_size()[1]<=660
    print('EDITOR',ed.dialog.get_position(),ed.dialog.get_size())
    idx=next(i for i,w in enumerate(ed.targets) if w.get_pid()==child.pid and w.get_name()=='DDS-POINT-TARGET')
    ed.windows.set_active(idx)
    ed.preview()
    wait(.7)
    assert ed.image and ed.image.get_width()==600 and ed.image.get_height()==400,ed.status.get_text()
    x,y,w,h=ed.rect
    ed.place(ed.area,SimpleNamespace(button=1,x=x+w*.25,y=y+h*.75))
    assert ed.points=={304:[.25,.75]}
    assert ed.save()
    ed.keys.set_active_id('305')
    ed.place(ed.area,SimpleNamespace(button=1,x=x+w*.75,y=y+h*.25))
    ed.names.get_child().set_text('第二套')
    assert ed.save()
    assert len(dp.read(ed.app_id))==2
    ed.names.set_active(0)
    assert ed.points=={304:[.25,.75]},ed.points
    ed.names.set_active(1)
    assert len(ed.points)==2
    ed.clear()
    assert len(ed.points)==1
    ed.keys.set_active_id('1000')
    ed.place(ed.area,SimpleNamespace(button=1,x=x+w*.33,y=y+h*.5))
    ed.radius.set_value(21)
    ed.keys.set_active_id('1001')
    ed.place(ed.area,SimpleNamespace(button=1,x=x+w*.67,y=y+h*.5))
    ed.radius.set_value(8)
    ed.names.get_child().set_text('双摇杆')
    assert ed.save() and ed.multi.get_active()
    ed.names.set_active(0)
    ed.names.set_active(2)
    assert ed.points[1000][2]==.21 and ed.points[1001][2]==.08
    ed.keys.set_active_id('1000')
    assert ed.radius.get_value()==21
    print('DDS_STICK_PROFILE_OK')
    assert not dp.read('different-title')
    wait()
    target=ed.target
    ed.dialog.destroy()
    wait()
    print('DDS_POINT_EDITOR_OK')
    if b'linux,dummy-virt' not in Path('/proc/device-tree/compatible').read_bytes():
        return
    ptr=runpy.run_path(str(base/'dds-map'))['Pointer']()
    m=dp.Points(ptr,target,ed.points)
    xid=str(target.get_xid())
    def command(*args):
        subprocess.run(['xdotool',*args],check=True)
        wait()
    def touch():
        m.event(1,304,1)
        wait(.1)
        if not m.held:
            print('missed',m.focused(),dp.hit(ptr.display,ptr.x,target.get_xid()))
            subprocess.run(['xdotool','getmouselocation'])
        assert m.held==304
        m.event(1,304,0)
        wait(.1)
    try:
        command('windowactivate',xid)
        touch()
        command('windowsize',xid,'400','300','windowmove',xid,'350','750')
        command('windowactivate',xid)
        print('RECT',target.get_client_window_geometry(),m.focused())
        overlay=Gtk.Window(type=Gtk.WindowType.POPUP)
        overlay.set_default_size(120,120)
        overlay.move(400,920)
        overlay.show_all()
        wait()
        assert m.focused()
        m.event(1,304,1)
        assert m.held is None
        m.event(1,304,0)
        overlay.destroy()
        wait()
        print('DDS_POINT_OVERLAY_OK')
        touch()
        wait(.45)
        m.event(1,304,1)
        assert m.held==304
        app.win.show_all()
        app.win.present()
        wait()
        m.tick(.01)
        assert m.held is None and not m.focused()
        m.event(1,304,0)
        m.event(1,304,1)
        assert m.held is None
        m.event(1,304,0)
        wait()
        print('DDS_POINT_FOCUS_OK')
    finally:
        m.release()
        ptr.close()
with tempfile.TemporaryDirectory() as d:
    os.environ['XDG_CONFIG_HOME']=d
    child=subprocess.Popen([sys.executable,__file__,'--window'],stdout=subprocess.PIPE,text=True)
    try:
        wait(.9)
        run()
    finally:
        child.terminate()
        out=child.communicate(timeout=4)[0]
        print(out)
    if b'linux,dummy-virt' in Path('/proc/device-tree/compatible').read_bytes():
        presses=[s for s in out.splitlines() if s.startswith('button-press')]
        assert presses==['button-press 150 299','button-press 100 224','button-press 100 224'],presses
        print('DDS_POINT_CROSS_SCREEN_OK')
