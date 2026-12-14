"""Exercise both display positions and the quick panel as a local desktop user."""
import sys, os, runpy, time, subprocess
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin')
sys.path.insert(0,'/usr/local/bin')
mod=runpy.run_path(str(root/'dds-control'),run_name='ddshudtest')
Gtk=mod['Gtk']
app=mod['Panel']()
assert app.register(None) and not app.get_is_remote()
def drain():
    for i in range(25):
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.02)
def info():
    return [s for s in subprocess.check_output(['xwininfo','-root','-tree'],text=True).splitlines()
            if 'Dds-monitor' in s and '性能浮窗' in s]
def focus():
    raw=subprocess.check_output(['xprop','-root','_NET_ACTIVE_WINDOW'],text=True)
    token=raw.partition('#')[2].split(',')[0].strip()
    return int(token,16) if token else 0
assert not info(),'Close the monitor first'
os.environ['PATH']=str(root)+':'+os.environ['PATH']
try:
    virtual=b'linux,dummy-virt' in Path('/proc/device-tree/compatible').read_bytes()
    if virtual:
        probe=Gtk.Window(title='DDS Strip input probe')
        probe.set_decorated(False)
        probe.set_default_size(300,110)
        pressed=[]
        from gi.repository import Gdk
        probe.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        probe.connect('button-press-event',lambda *_: pressed.append(True) or True)
    for i in range(3):
        if virtual and i<2:
            probe.move(440,725 if i==0 else 35)
            probe.show_all()
            probe.present()
            drain()
        app.activate()
        drain()
        win=app.get_active_window()
        x,y=win.get_position()
        w,h=win.get_size()
        print('panel',x,y,w,h,flush=True)
        assert x>=120 and x+w<=1080 and y>=720 and y+h<=1440
        menus={b.get_label():[x.get_label() for x in b.display_menu.get_children()]
               for b in win.get_child().get_children() if hasattr(b,'display_menu')}
        assert menus=={'截图与投屏':['截图与录屏','无线投屏'],'手柄设置':['游戏手柄调节','手柄测试'],'显示设置':['夜间显示','显示器布局']},menus
        button=next(b for b in win.get_child().get_children() if hasattr(b,'hud_menu'))
        button.hud_menu.get_children()[i].activate()
        drain()
        for _ in range(6):
            if bool(info())==(i<2): break
            drain()
        print(info(),flush=True)
        if i<2:
            assert len(info())==1 and ('+728' if i==0 else '+36') in info()[0]
            assert int(info()[0].split()[0],16)!=focus()
            if virtual:
                subprocess.run(['xdotool','mousemove','600','743' if i==0 else '50','click','1'],check=True)
                drain()
                assert len(pressed)==i+1,pressed
                print('DDS_PASS_THROUGH',i,flush=True)
        else:
            assert not info()
    print('DDS_MONITOR_OK')
finally:
    subprocess.run([root/'dds-monitor','--off'],timeout=4)
