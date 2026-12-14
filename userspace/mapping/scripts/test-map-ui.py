"""Run on an idle DDS desktop. Exercise real grab and cleanup without emitting events."""
import runpy, os, sys, time
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib, Gio
root=Path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin')
sys.path[:0]=[str(root),'/usr/local/bin']
mod=runpy.run_path(str(root/'dds-map'),run_name='ddsmaptest')
assert mod['active']()
class Silent:
    def close(self): pass
    def send(self,*_): pass
    def move(self,*_): pass
    def switch(self): pass
mod['main'].__globals__['Pointer']=Silent
bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
for app in ('org.dds.GamepadMapping','org.dds.QuickControls'):
    assert not bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus',
          'NameHasOwner',GLib.Variant('(s)',(app,)),None,Gio.DBusCallFlags.NONE,500,None).unpack()[0]
def geom(w):
    x,y=w.get_position()
    width,height=w.get_size()
    print('window',x,y,width,height,flush=True)
    assert 120<=x and 720<=y and x+width<=1080 and y+height<=1440
if '--panel' in sys.argv:
    panel=runpy.run_path(str(Path("/usr/local/bin")/'dds-control'),run_name='ddscontroltest')['Panel']()
    assert panel.register(None) and not panel.get_is_remote()
    panel.activate()
    for _ in range(20):
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.02)
    w=panel.get_active_window()
    geom(w)
    buttons={b.get_label():b for b in w.get_child().get_children() if isinstance(b,Gtk.Button)}
    assert '手柄映射' in buttons and '关闭' in buttons
    w.close()
    sys.exit(0)
import subprocess,tempfile
subprocess.run([sys.executable,__file__,str(root),'--panel'],check=True)
scratch=tempfile.TemporaryDirectory()
os.environ['XDG_CONFIG_HOME']=scratch.name
child=subprocess.Popen([sys.executable,str(Path(__file__).with_name('test-points.py')),'--window'])
sys.argv=sys.argv[:1]
done=[]
def test():
    app=next(w.get_application() for w in Gtk.Window.list_toplevels() if w.get_title()=="RG DDS · 手柄映射")
    try:
        geom(app.win)
        for name in ('双屏鼠标','键盘导航'):
            button=next(b for b in app.win.get_child().get_children() if isinstance(b,Gtk.Button) and b.get_label()==name)
            button.clicked()
            assert app.fd is not None and not app.win.get_visible(),app.message.get_text()
            assert app.tick()
            app.activate()
            assert app.fd is None and app.win.get_visible()
            fd=mod['controller']()
            os.close(fd)
            done.append(name)
        for multi in (False,True):
            app.edit()
            ed=app.editor
            idx=next(i for i,w in enumerate(ed.targets) if w.get_pid()==child.pid)
            ed.windows.set_active(idx)
            ed.points={304:[.5,.5]}
            ed.multi.set_active(multi)
            ed.start()
            assert type(app.mapping).__name__==('Multi' if multi else 'Points'),ed.status.get_text()
            assert app.fd is not None and app.mapping.win.get_pid()==child.pid
            app.activate()
            assert app.fd is None and app.editor is None
            done.append('十点触摸' if multi else '游戏落点')
    finally:
        app.quit()
    return False
GLib.timeout_add(600,test)
try:
    mod['main']()
finally:
    child.terminate()
    child.wait(timeout=4)
    scratch.cleanup()
assert len(done)==4
print('DDS_MAP_UI_OK',done)
