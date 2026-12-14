"""Offline input mapping tests. --guest sends XTest events only to QEMU's dummy X server."""
from pathlib import Path
import runpy, sys

guest = '--guest' in sys.argv
source = Path('/usr/local/bin') if guest else Path('desktop')
mod = runpy.run_path(str(source/'dds-map'))
Mapping = mod['Mapping']
dest = mod['destination']
boxes = [(0,0,1200,720),(120,720,960,720)]
assert dest(boxes,1199,719)==(600,1080)
assert dest(boxes,120,720)==(600,360)

class Recorder:
    def __init__(self): self.calls=[]
    def send(self,*a): self.calls.append(a)
    def move(self,*a): self.calls.append(('move',*a))
    def switch(self): self.calls.append('switch')

out = Recorder()
m = Mapping(out,True)
def event(t,k,v):
    assert m.event(t,k,v)
    assert m.event(0,0,0)
event(3,0,2000)
m.tick(.02)
assert not out.calls
event(1,304,1)
event(3,0,16384)
event(3,4,-16384)
for i in range(6): m.tick(.016)
event(1,304,0)
event(1,318,1)
assert out.calls[0]==(1,True) and out.calls[-2:]==[(1,False),'switch']
assert sum(e[1] for e in out.calls if e[0]=='move')==100
assert (4,True) in out.calls and (4,False) in out.calls
m = Mapping(out,False)
event(3,0,-12000)
event(3,16,-1)
event(3,0,0)
assert m.held=={'Left'}
event(3,16,0)
assert not m.held
event(1,304,1)
event(1,314,1)
assert not m.event(1,315,1)
m.release()
assert out.calls[-1]==('Return',False)
assert not m.event(0,3,0)
print('DDS_MAP_LOGIC_OK')
if not guest: sys.exit()
assert b'linux,dummy-virt' in Path('/proc/device-tree/compatible').read_bytes()
import gi,time,subprocess
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,Gdk
win = Gtk.Window()
win.set_decorated(False)
win.set_default_size(600,420)
win.move(300,150)
seen=[]
win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
               Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK)
for name in ['button-press','button-release','scroll','key-press','key-release']:
    win.connect(name+'-event',lambda w,e,n=name: seen.append((n,getattr(e,'keyval',0))))
win.show_all()
win.present()
def drain():
    for i in range(20):
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.01)
def pos():
    drain()
    return tuple(Gdk.Display.get_default().get_default_seat().get_pointer().get_position()[1:])
drain()
subprocess.run(['xdotool','mousemove','600','360'],check=True)
p=mod['Pointer']()
try:
    assert pos()==(600,360)
    p.switch()
    assert pos()==(600,1080),pos()
    p.switch()
    assert pos()==(600,360),pos()
    print('DDS_MAP_SCREENS_OK')
    m=Mapping(p,True)
    event(1,304,1)
    event(3,0,16384)
    m.tick(.02)
    event(1,304,0)
    assert pos()[0]>600
    event(3,4,16384)
    for i in range(6):m.tick(.016)
    m=Mapping(p,False)
    event(1,304,1)
    event(1,304,0)
    drain()
    print(seen)
    assert {'button-press','button-release','scroll','key-press','key-release'} <= {e[0] for e in seen}
    assert ('key-press',Gdk.KEY_Return) in seen
    print('DDS_MAP_XTEST_OK')
finally:
    p.close()
    win.destroy()
