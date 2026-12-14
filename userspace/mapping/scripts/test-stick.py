"""Exercise drag state transitions without generating desktop input."""
from pathlib import Path
import sys, math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from dds_points import Multi, stick_position, validate

class Surface:
    focused=True
    box=(100,100,720,240)
    blocked=False
    def __init__(self):
        self.sent=[]
    def get_xid(self):return 8
    def get_screen(self):return self
    def get_windows(self):return [self]
    def get_active_window(self):return self if self.focused else None
    def get_client_window_geometry(self):return self.box
    def is_minimized(self):return False
    def locate(self,x,y,target):
        if not self.blocked: return x,y
    def send(self,*args):self.sent.append(args)
    def ping(self):pass

s=Surface()
binding=[.5,.5,.2]
m=Multi(s,s,{1000:binding})
def axis(v):
    m.event(3,0,v)
    m.tick(.016)
axis(2600)
assert not s.sent
axis(3300)
assert s.sent==[(1000,True,460,220)]
axis(2600)
assert m.held=={1000}
axis(0)
assert not m.held
for attr,value in [('focused',False),('box',(0,0,720,240)),('blocked',True)]:
    axis(15000)
    axis(16000)
    assert m.held
    old=getattr(s,attr)
    setattr(s,attr,value)
    axis(10000)
    assert not m.held and s.sent[-1]==(1000,False)
    setattr(s,attr,old)
    axis(11000)
    assert not m.held
    axis(0)
    assert not m.blocked
for dx,dy in [(16384,16384),(-16384,-16384),(0,-16384)]:
    x,y=stick_position(s.box,binding,dx,dy)
    assert abs(math.hypot(x-460,y-220)-48)<1
assert stick_position(s.box,[0,0,.35],-16000,-16000)==(100,100)
for param in ([0,0],[0,0,.02],[0,0,.36],[0,0,float('inf')]):
    try: validate({'bad':{1001:param}})
    except ValueError: continue
    raise AssertionError('invalid binding')
print('PASS dead zone, hysteresis, focus, geometry, occlusion, recenter, diagonal radius, edges, bounds')
