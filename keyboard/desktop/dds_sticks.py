"""Two independent keyboard cursors or desktop pointer for RG DDS."""
import os, time, math, runpy, struct, json
from pathlib import Path
from gi.repository import GLib,Gdk

prefs=Path.home()/'.config/dds/sticks.json'
def options():
    try:
        v=json.loads(prefs.read_text())
        return v.get('mouse') is True,v.get('dual') is True
    except (OSError,ValueError,AttributeError):return False,False

def speed(x):
    return math.copysign(min(1,max(0,(abs(x)/16384-.18)/.82))**1.65,x)

class Sticks:
    event=struct.Struct('@llHHi')
    def __init__(self,app):
        self.app=app
        self.mouse,self.dual=options()
        self.fd=None
        self.hold=False
        self.timer=0
        self.mapping=None
        self.status=''
        self.axes=dict.fromkeys((0,1,3,4),0)
        self.pos=[[282.,315.],[675.,315.]]
        self.focus=[None,None]
        self.down=set()
        self.pending=[0.,0.]
        self.check=0
        self.last=time.monotonic()
        self.typing=False
    def change(self,which):
        setattr(self,which,not getattr(self,which))
        prefs.parent.mkdir(parents=True,exist_ok=True)
        tmp=prefs.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(mouse=self.mouse,dual=self.dual)))
        tmp.replace(prefs)
        self.sync()
    def sync(self):
        a=self.app
        if self.mouse!=self.hold:
            if self.mouse:a.hold()
            else:a.release()
            self.hold=self.mouse
        typing=bool(a.win and self.dual and not a.settings and a.mode!='触摸板')
        if typing!=self.typing:
            self.reset()
            self.typing=typing
        if self.mouse or typing:
            if not self.timer:
                self.check=0
                self.timer=GLib.timeout_add(16,self.tick)
        else:
            self.disconnect()
            if self.timer:GLib.source_remove(self.timer)
            self.timer=0
    def repaint(self):
        if not self.typing:return
        for i in range(2):
            x,y=self.pos[i]
            target=None
            dist=1e9
            for b in self.app.keys+self.app.slots+[self.app.prev,self.app.next]:
                if not b.get_mapped() or not b.get_sensitive():continue
                p=b.translate_coordinates(self.app.win,0,0)
                if not p:continue
                u,v=p
                w,h=b.get_allocated_width(),b.get_allocated_height()
                d=max(u-x,x-u-w,0)**2+max(v-y,y-v-h,0)**2
                if d<dist:dist,target=d,b
            self.mark(i,target)
    def mark(self,i,target):
        old=self.focus[i]
        if old is target:return
        cls=('stickleft','stickright')[i]
        if old is not None:old.get_style_context().remove_class(cls)
        self.focus[i]=target
        if target is not None:target.get_style_context().add_class(cls)
    def reset(self):
        for k in list(self.down):
            if k in (310,311):self.app.pointer.button(1 if k==310 else 3,False,desktop=True)
        self.down.clear()
        self.pending=[0.,0.]
        self.axes=dict.fromkeys(self.axes,0)
        for i in range(2):self.mark(i,None)
    def disconnect(self):
        self.reset()
        if self.fd is not None:os.close(self.fd)
        self.fd=None
    def event_in(self,t,k,v):
        if t==0 and k==3:raise OSError('SYN_DROPPED')
        if t==3 and k in self.axes:self.axes[k]=v
        if t!=1 or v not in (0,1):return
        if k in (310,311) and self.mouse:
            if bool(v)==(k in self.down):return
            self.mouse_position()
            self.app.pointer.button(1 if k==310 else 3,v,desktop=True)
        elif k in (312,313,317,318) and self.typing:
            if v and k not in self.down:
                self.repaint()
                b=self.focus[int(k in (313,318))]
                if b is not None:b.clicked()
        else:return
        if v:self.down.add(k)
        else:self.down.discard(k)
    def mouse_position(self):
        _,x,y=Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
        # Keep fractional movement until the pointer has actually moved a pixel.
        if [round(n) for n in self.app.pointer.pos]!=[x,y]:
            self.app.pointer.pos=[x,y]
    def step(self,dt):
        x,y,h,v=(speed(self.axes[a]) for a in (0,1,3,4))
        if self.typing:
            for i,(dx,dy) in enumerate(((x,y),(h,v))):
                u,w=self.pos[i]
                self.pos[i]=[min(948 if i else 569,max(391 if i else 12,u+dt*dx*620)),
                             min(self.app.key_bottom,max(36,w+dt*dy*620))]
            self.repaint()
        elif self.mouse:
            if x or y:
                self.mouse_position()
                self.app.pointer.move(x*dt*980,y*dt*980,desktop=not self.app.win or self.app.settings)
            for i,val in enumerate((h,v)):
                if not val or val*self.pending[i]<0:self.pending[i]=0
                self.pending[i]+=val*dt*14
                n=int(self.pending[i])
                if n:
                    self.pending[i]-=n
                    self.mouse_position()
                    self.app.pointer.click(((6,7),(4,5))[i][int(n>0)],desktop=True)
    def tick(self):
        now=time.monotonic()
        dt=min(.05,now-self.last)
        self.last=now
        try:
            if now>=self.check:
                self.check=now+.5
                if not self.mapping:self.mapping=runpy.run_path('/usr/local/bin/dds-map')
                if not self.mapping['active']():
                    self.disconnect()
                elif self.fd is None:
                    self.fd=self.mapping['controller']()
                    self.reset()
            if self.fd is not None:
                for _ in range(4):
                    try:buf=os.read(self.fd,self.event.size*128)
                    except BlockingIOError:break
                    if not buf:raise OSError('disconnected')
                    for _,_,t,k,v in self.event.iter_unpack(buf):self.event_in(t,k,v)
                self.step(dt)
        except Exception as exc:
            self.disconnect()
            if self.status!=str(exc):print('DDS sticks:',exc,flush=True)
            self.status=str(exc)
            self.check=now+2
        return True
