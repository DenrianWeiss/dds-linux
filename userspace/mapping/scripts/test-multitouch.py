"""Exercise the private touch socket using a temporary, focused GTK test surface."""
import os,runpy,sys,time
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Wnck','3.0')
from gi.repository import Gtk,Gdk,Wnck
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/usr/local/bin')
sys.path.insert(0,str(base))
from dds_points import Multi, Touch, BUTTONS, point
ptr=runpy.run_path(str(base/'dds-map'))['Pointer']
def wait(delay=.2):
    end=time.monotonic()+delay
    while time.monotonic()<end:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.005)
screen=Wnck.Screen.get_default()
events=[]
updates=[]
def receive(w,e):
    if e.type==Gdk.EventType.TOUCH_UPDATE: updates.append((round(e.x),round(e.y)))
    if e.type in (Gdk.EventType.TOUCH_BEGIN,Gdk.EventType.TOUCH_END,Gdk.EventType.TOUCH_CANCEL):
        events.append((e.type,round(e.x),round(e.y)))
    return True
window=Gtk.Window(title='RG DDS · 多点测试')
window.set_default_size(720,240)
window.set_decorated(False)
window.set_keep_above(True)
window.add_events(Gdk.EventMask.TOUCH_MASK)
window.connect('touch-event',receive)
window.add(Gtk.Label(label='正在验证触点，请稍候'))
window.move(240,200)
window.show_all()
window.present()
wait(.5)
screen.force_update()
target=screen.get_active_window()
assert target and target.get_pid()==os.getpid() and target.get_xid()==window.get_window().get_xid()
keys=list(BUTTONS)
points={k:(.1+(i%5)*.2,.25+(i//5)*.5) for i,k in enumerate(keys)}
m=Multi(Touch(ptr()),target,points)
try:
    wait(.3)
    for y in [200,750]:
        events.clear()
        window.move(240,y)
        window.present()
        wait(.35)
        screen.force_update()
        rect=tuple(target.get_client_window_geometry())
        print('target',rect,flush=True)
        assert m.focused() and rect==(240,y,720,240)
        for key in keys:
            m.event(1,key,1)
        wait(.25)
        print('held',len(m.held),'events',[(x,y) for t,x,y in events],flush=True)
        assert len(m.held)==len(keys)
        for key in keys[::2]: m.event(1,key,0)
        wait(.15)
        assert m.held==set(keys[1::2])
        m.release()
        wait(.25)
        print('events after release',len(events),flush=True)
        begins=[(x,y) for t,x,y in events if t==Gdk.EventType.TOUCH_BEGIN]
        assert len(begins)==10 and sum(t==Gdk.EventType.TOUCH_END for t,x,y in events)==10
        for xy in points.values():
            px,py=point((0,0,720,240),xy)
            assert any(abs(x-px)<=2 and abs(y-py)<=2 for x,y in begins)
        print('DDS_MT_OK',y)
        events.clear()
        updates.clear()
        m.points.update({1000:[.25,.5,.2],1001:[.75,.5,.2]})
        m.event(3,0,1000)
        m.tick(.016)
        assert not m.held
        m.event(3,0,16384)
        m.event(3,4,-16384)
        m.tick(.016)
        wait(.08)
        m.tick(.016)
        wait(.1)
        assert m.held=={1000,1001}
        print('updates',updates,flush=True)
        assert all(any(abs(px-x)<=2 and abs(py-y)<=2 for x,y in updates)
                   for px,py in [(228,120),(539,72)])
        for key in keys: m.event(1,key,1)
        assert len(m.held)==10 and m.held=={1000,1001,*keys[:8]}
        wait(.08)
        for key in keys: m.event(1,key,0)
        m.event(3,0,0)
        m.event(3,4,16384)
        m.tick(.016)
        wait(.1)
        assert m.held=={1001}
        assert any(abs(x-539)<=2 and abs(y-168)<=2 for x,y in updates)
        m.event(3,4,0)
        m.tick(.016)
        wait(.12)
        assert not m.held and not m.out.slots
        assert sum(t==Gdk.EventType.TOUCH_BEGIN for t,x,y in events)==10
        assert sum(t==Gdk.EventType.TOUCH_END for t,x,y in events)==10
        print('DDS_STICK_DRAG_OK',y,flush=True)
    events.clear()
    m.event(1,304,1)
    wait(.12)
    assert m.held=={304}
    m.out.conn.close()
    wait(.5)
    assert [t for t,x,y in events]==[Gdk.EventType.TOUCH_BEGIN,Gdk.EventType.TOUCH_END],events
    print('DDS_MT_DISCONNECT_OK')
    m.held.clear()
finally:
    if m.out.conn.fileno()>=0: m.release()
    m.out.close()
    window.destroy()
wait(.35)
import socket,subprocess
bad=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET)
bad.settimeout(3)
bad.connect('/run/dds-touch.sock')
assert bad.recv(2)==b'OK'
bad.sendall(b'bad input')
assert bad.recv(1)==b''
bad.close()
wait(.35)
assert subprocess.run(['xinput','list','--id-only','RG DDS Game Touch'],capture_output=True).returncode!=0
print('DDS_MT_INVALID_OK')
