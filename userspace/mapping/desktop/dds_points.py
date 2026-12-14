"""Per-application DDS pointer profiles. No screen images are persisted."""
import ctypes as c
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

BUTTONS = {304:'A',305:'B',307:'X',308:'Y',310:'L1',311:'R1',312:'L2',313:'R2',317:'L3',318:'R3'}


STICKS = {1000:'左摇杆',1001:'右摇杆'}
AXES = {1000:(0,1),1001:(3,4)}
CONTROLS = {**BUTTONS,**STICKS}


def stick_position(rect, binding, dx, dy):
    x,y,w,h=rect
    cx,cy=point(rect,binding)
    magnitude=math.hypot(dx,dy)
    extent=max(0,min(1,(magnitude/16384-.14)/.86))*binding[2]*min(w,h)
    scale=extent/max(1,magnitude)
    return (min(x+w-1,max(x,cx+round(dx*scale))),
            min(y+h-1,max(y,cy+round(dy*scale))))


def profiles(app_id):
    folder = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'dds'/'points'
    return folder/(hashlib.sha256(app_id.encode()).hexdigest()+'.json')


def validate(data):
    if not isinstance(data,dict) or len(data)>64:
        raise ValueError('方案文件无效')
    for name, points in data.items():
        if not isinstance(name,str) or not 1<=len(name.strip())<=32 or not isinstance(points,dict):
            raise ValueError('方案名无效')
        for key, xy in points.items():
            if (key not in CONTROLS or not isinstance(xy,(list,tuple)) or
                    len(xy)!=(3 if key in STICKS else 2) or
                    not all(type(v) in (int,float) and 0<=v<=1 for v in xy) or
                    (key in STICKS and not .03<=xy[2]<=.35)):
                raise ValueError('坐标无效')
    return data


def read(app_id):
    path = profiles(app_id)
    if not path.exists():
        return {}
    raw = json.loads(path.read_text())
    if not isinstance(raw,dict) or not all(isinstance(p,dict) for p in raw.values()):
        raise ValueError('方案文件无效')
    return validate({n:{int(k):v for k,v in p.items()} for n,p in raw.items()})


def write(app_id, data):
    validate(data)
    path = profiles(app_id)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as tmp:
        json.dump(data,tmp,ensure_ascii=False)
    os.replace(tmp.name,path)


def point(rect, xy):
    x,y,w,h = rect
    return x+round(xy[0]*(w-1)), y+round(xy[1]*(h-1))


def fit(w,h,width,height):
    scale=min(width/w,height/h)
    a,b=max(1,round(w*scale)),max(1,round(h*scale))
    return (width-a)//2,(height-b)//2,a,b


def hit(display, xlib, target):
    # XQueryPointer reports the immediate child. Traverse WM frame windows.
    root,child = c.c_ulong(),c.c_ulong()
    current = xlib.XDefaultRootWindow(display)
    coords = [c.c_int() for _ in range(5)]
    for _ in range(12):
        if not xlib.XQueryPointer(display,c.c_ulong(current),c.byref(root),c.byref(child),
                                  *(c.byref(v) for v in coords)) or not child.value:
            return False
        if child.value == target:
            return True
        current = child.value
    return False


class Points:
    def __init__(self, output, win, points):
        self.out,self.win,self.points = output,win,dict(points)
        self.screen = win.get_screen()
        self.down = set()
        self.held = None

    def focused(self):
        return self.win == self.screen.get_active_window() and not self.win.is_minimized()

    def release(self):
        if self.held is not None:
            self.out.send(1,False)
            self.held = None

    def tick(self,dt):
        if self.win not in self.screen.get_windows():
            raise RuntimeError('目标窗口已关闭')
        if self.held is not None and not self.focused():
            self.release()

    def event(self,kind,code,value):
        if (kind,code)==(0,3):
            return False
        if kind!=1 or value not in (0,1):
            return True
        if not value:
            self.down.discard(code)
            if code==self.held:
                self.release()
            return True
        self.down.add(code)
        if {314,315} <= self.down:
            return False
        if code not in self.points or self.held is not None:
            return True
        self.screen.force_update()
        if not self.focused():
            return True
        x,y = point(self.win.get_client_window_geometry(), self.points[code])
        p = self.out
        p.test.XTestFakeMotionEvent(p.display,-1,x,y,c.c_ulong(0))
        p.x.XSync(p.display,0)
        if hit(p.display,p.x,self.win.get_xid()) and self.focused():
            self.held = code
            p.send(1,True)
        return True


class Touch:
    """Coordinate-only client. It never receives a uinput file descriptor."""
    def __init__(self,pointer):
        import socket,subprocess,time
        self.pointer=pointer
        self.slots={}
        self.conn=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        try:
            self.conn.settimeout(2)
            self.conn.connect('/run/dds-touch.sock')
            if self.conn.recv(2)!=b'OK':
                raise RuntimeError('当前会话无法使用多点触摸')
            end=time.monotonic()+2
            while True:
                r=subprocess.run(['xinput','list','--id-only','RG DDS Game Touch'],
                                 capture_output=True,timeout=1)
                if r.returncode==0 and r.stdout.strip().isdigit():
                    break
                if time.monotonic()>end:
                    raise RuntimeError('未找到虚拟触屏')
                time.sleep(.08)
            self.next_ping=0
        except BaseException:
            self.close()
            raise

    def close(self):
        self.conn.close()
        self.pointer.close()

    def ping(self):
        import time
        if time.monotonic()>=self.next_ping:
            self.conn.sendall(b'.')
            self.next_ping=time.monotonic()+.5

    def send(self,key,pressed,x=0,y=0):
        import struct
        if key not in self.slots:
            if not pressed:
                return
            self.slots[key]=next(i for i in range(10) if i not in self.slots.values())
        self.conn.sendall(struct.pack('<BBHH',self.slots[key],pressed,x,y))
        if not pressed:
            del self.slots[key]

    def locate(self,x,y,xid):
        # Resolve the topmost client at the proposed point without moving a mouse.
        from gi.repository import Gdk
        root_window=Gdk.get_default_root_window()
        w,h=root_window.get_width(),root_window.get_height()
        if not (0<=x<w and 0<=y<h):
            return None
        p=self.pointer
        root=c.c_ulong(p.x.XDefaultRootWindow(p.display))
        window=c.c_ulong(root.value)
        child=c.c_ulong()
        dx,dy=c.c_int(),c.c_int()
        for _ in range(12):
            if not p.x.XTranslateCoordinates(p.display,root,window,x,y,
                      c.byref(dx),c.byref(dy),c.byref(child)) or not child.value:
                return None
            if child.value==xid:
                return round((x+.5)*65535/w),round((y+.5)*65535/h)
            window.value=child.value
        return None


class Multi(Points):
    def __init__(self,output,win,points):
        super().__init__(output,win,points)
        self.held=set()
        self.axes=dict.fromkeys((0,1,3,4),0)
        self.blocked=set()
        self.positions={}

    def release(self):
        self.blocked.update(self.held.intersection(STICKS))
        self.positions.clear()
        for key in list(self.held):
            self.out.send(key,False)
            self.held.remove(key)

    def tick(self,dt):
        self.out.ping()
        if self.win not in self.screen.get_windows():
            raise RuntimeError('目标窗口已关闭')
        rect=tuple(self.win.get_client_window_geometry())
        if self.held and (not self.focused() or self.rect!=rect):
            self.release()
        if dt<=0:
            return
        for key,(ax,ay) in AXES.items():
            if key not in self.points:
                continue
            dx,dy=self.axes[ax],self.axes[ay]
            mag=math.hypot(dx,dy)/16384
            if mag<=.14:
                self.blocked.discard(key)
                if key in self.held:
                    self.out.send(key,False)
                    self.held.remove(key)
                    self.positions.pop(key,None)
                continue
            if key in self.blocked or (mag<.18 and key not in self.held):
                continue
            if not self.focused():
                self.blocked.add(key)
                continue
            # Begin each drag at the configured centre before the first move.
            if key not in self.held:
                if len(self.held)>=10:
                    self.blocked.add(key)
                    continue
                self.rect=rect
                pos=point(rect,self.points[key])
            else:
                pos=stick_position(rect,self.points[key],dx,dy)
            if pos==self.positions.get(key):
                continue
            coords=self.out.locate(*pos,self.win.get_xid())
            if not coords or not self.focused():
                if key in self.held:
                    self.out.send(key,False)
                    self.held.remove(key)
                self.positions.pop(key,None)
                self.blocked.add(key)
                continue
            self.out.send(key,True,*coords)
            self.positions[key]=pos
            self.held.add(key)

    def event(self,kind,code,value):
        if (kind,code)==(0,3):
            return False
        if kind==3 and code in self.axes:
            self.axes[code]=value
            return True
        if kind!=1 or value not in (0,1):
            return True
        if not value:
            self.down.discard(code)
            if code in self.held:
                self.out.send(code,False)
                self.held.remove(code)
            return True
        self.down.add(code)
        if {314,315} <= self.down:
            return False
        if code not in BUTTONS or code not in self.points or code in self.held or len(self.held)>=10:
            return True
        self.screen.force_update()
        self.tick(0)
        if self.focused():
            self.rect=tuple(self.win.get_client_window_geometry())
            coords=self.out.locate(*point(self.rect,self.points[code]),self.win.get_xid())
            if coords and self.focused():
                self.out.send(code,True,*coords)
                self.held.add(code)
        return True


class Editor:
    def __init__(self, app):
        import gi
        gi.require_version('Wnck','3.0')
        gi.require_version('GdkX11','3.0')
        from gi.repository import Gtk,Gdk,Wnck,GLib,Pango
        self.app = app
        self.dialog = d = Gtk.ApplicationWindow(application=app,title='RG DDS · 游戏落点')
        d.set_keep_above(True)
        d.set_resizable(False)
        d.connect('delete-event',self.back)
        grid = Gtk.Grid(column_spacing=10,row_spacing=8,margin=14,column_homogeneous=True)
        d.add(grid)
        self.status = Gtk.Label(label='选择游戏窗口，点击「预览」，再选按键并点画面设置落点')
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        grid.attach(self.status,0,0,6,1)
        def button(label,col,row,width,callback):
            widget=Gtk.Button(label=label)
            widget.set_size_request(-1,44)
            widget.connect('clicked',callback)
            grid.attach(widget,col,row,width,1)
        self.windows = Gtk.ComboBoxText()
        self.windows.get_cells()[0].set_property('ellipsize',Pango.EllipsizeMode.END)
        self.windows.get_cells()[0].set_property('width-chars',24)
        grid.attach(self.windows,0,1,4,1)
        screen = Wnck.Screen.get_default()
        screen.force_update()
        self.targets = [w for w in screen.get_windows_stacked()[::-1]
                        if w.get_window_type()==Wnck.WindowType.NORMAL and w.get_pid()!=os.getpid()
                        and w.get_class_group_name() and not w.is_skip_tasklist()]
        for w in self.targets:
            self.windows.append_text((w.get_name() or w.get_class_group_name())[:48])
        button('预览',4,1,2,self.preview)
        self.names = Gtk.ComboBoxText.new_with_entry()
        self.names.get_child().set_max_length(32)
        self.names.connect('changed',self.load)
        grid.attach(self.names,0,2,3,1)
        button('保存',3,2,1,self.save)
        button('删除方案',4,2,2,self.delete)
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(680,282)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.area.connect('draw',self.draw)
        self.area.connect('button-press-event',self.place)
        grid.attach(self.area,0,3,6,1)
        self.keys = Gtk.ComboBoxText()
        for code,label in CONTROLS.items():
            self.keys.append(str(code),label)
        self.keys.set_active(0)
        grid.attach(self.keys,0,4,2,1)
        button('清除此键',2,4,2,self.clear)
        button('返回',4,4,2,self.back)
        self.multi=Gtk.CheckButton(label='多点触摸（十点）')
        grid.attach(self.multi,0,5,2,1)
        button('保存并启用　·　SELECT + START 停止',2,5,4,self.start)
        self.radius=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,3,35,1)
        self.radius.set_digits(0)
        self.radius.set_value(14)
        self.radius.set_sensitive(False)
        self.radius.connect('value-changed',self.resize_stick)
        self.keys.connect('changed',self.select_control)
        grid.attach(Gtk.Label(label='摇杆半径（短边 %）'),0,6,2,1)
        grid.attach(self.radius,2,6,4,1)
        self.target = self.image = None
        self.points = {}
        self.windows.connect('changed',self.choose)
        self.windows.set_active(0)
        if not self.targets:
            self.status.set_text('请先打开游戏窗口，再返回这里')
        d.show_all()
        display=Gdk.Display.get_default()
        geom=max((display.get_monitor(i).get_geometry() for i in range(display.get_n_monitors())),key=lambda g:g.y)
        width,height=d.get_size()
        d.move(geom.x+(geom.width-width)//2,geom.y+(geom.height-height)//2)

    def choose(self,*_):
        self.image=None
        self.points={}
        self.area.queue_draw()
        self.target=self.targets[self.windows.get_active()]
        self.app_id=self.target.get_class_group_name()
        try:
            self.data=read(self.app_id)
        except (ValueError,OSError) as e:
            self.target=None
            self.status.set_text(str(e))
            return
        self.refresh(next(iter(self.data),'默认'))
        self.status.set_text('选择方案或输入新名称　·　点击预览后可编辑落点')

    def refresh(self,name):
        self.names.remove_all()
        for label in self.data:
            self.names.append_text(label)
        if name in self.data:
            self.names.set_active(list(self.data).index(name))
        else:
            self.names.get_child().set_text(name)

    def select_control(self,*_):
        key=int(self.keys.get_active_id())
        self.radius.set_sensitive(key in STICKS)
        if key in STICKS:
            self.multi.set_active(True)
            self.radius.set_value(round(100*self.points.get(key,[0,0,.14])[2]))

    def resize_stick(self,*_):
        key=int(self.keys.get_active_id())
        if key in STICKS and key in self.points:
            self.points[key]=[*self.points[key][:2],self.radius.get_value()/100]
            self.area.queue_draw()

    def load(self,*_):
        if self.names.get_active()>=0:
            self.points=dict(self.data[self.names.get_active_text()])
            if self.points.keys() & STICKS.keys():
                self.multi.set_active(True)
            self.select_control()
            self.area.queue_draw()

    def save(self,*_):
        if not self.target or not self.points:
            self.status.set_text('请先设置至少一个落点')
            return False
        name=self.names.get_active_text().strip()
        updated={**self.data,name:self.points}
        try:
            write(self.app_id,updated)
        except (OSError,ValueError) as e:
            self.status.set_text(str(e))
            return False
        self.data=updated
        self.refresh(name)
        self.status.set_text('方案已保存')
        return True

    def delete(self,*_):
        from gi.repository import Gtk
        name=self.names.get_active_text().strip()
        if not self.target or name not in self.data:
            return
        confirm=Gtk.MessageDialog(transient_for=self.dialog,modal=True,
            message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.OK_CANCEL,
            text=f'删除方案「{name}」？')
        answer=confirm.run()
        confirm.destroy()
        if answer==Gtk.ResponseType.OK:
            updated={k:v for k,v in self.data.items() if k!=name}
            try:
                write(self.app_id,updated)
            except OSError as e:
                self.status.set_text(str(e))
                return
            self.data=updated
            self.points={}
            self.refresh(next(iter(self.data),'默认'))
            self.area.queue_draw()

    def preview(self,*_):
        from gi.repository import Gdk,GdkX11,GLib
        win=self.target
        if not win or win not in win.get_screen().get_windows() or win.is_minimized():
            self.status.set_text('请先恢复目标窗口')
            return
        self.dialog.hide()
        def capture():
            try:
                x,y,w,h=win.get_client_window_geometry()
                if w*h>16000000:
                    raise ValueError('预览尺寸过大')
                foreign=GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(),win.get_xid())
                if not foreign:
                    raise ValueError('窗口已关闭')
                self.image=Gdk.pixbuf_get_from_window(foreign,0,0,w,h)
                if not self.image:
                    raise ValueError('无法预览此窗口')
                self.status.set_text('选择下方按键，点击预览定位　·　仅保存相对坐标')
            except Exception as e:
                self.image=None
                self.status.set_text(str(e))
            finally:
                self.dialog.show()
                self.dialog.present()
                self.area.queue_draw()
            return False
        GLib.timeout_add(200,capture)

    def draw(self,area,cr):
        from gi.repository import Gdk
        w,h=area.get_allocated_width(),area.get_allocated_height()
        cr.set_source_rgb(.07,.10,.15)
        cr.paint()
        if not self.image:
            cr.set_source_rgb(1,1,1)
            cr.set_font_size(18)
            cr.move_to(w/2-95,h/2)
            cr.show_text('点击预览读取游戏画面')
            return
        iw,ih=self.image.get_width(),self.image.get_height()
        self.rect=fit(iw,ih,w,h)
        x,y,rw,rh=self.rect
        cr.save()
        cr.translate(x,y)
        cr.scale(rw/iw,rh/ih)
        Gdk.cairo_set_source_pixbuf(cr,self.image,0,0)
        cr.paint()
        cr.restore()
        for key,xy in self.points.items():
            px,py=point(self.rect,xy)
            if key in STICKS:
                cr.arc(px,py,xy[2]*min(rw,rh),0,2*math.pi)
                cr.set_source_rgba(.1,.75,1,.35)
                cr.fill_preserve()
                cr.set_source_rgb(.1,.85,1)
                cr.set_line_width(2)
                cr.stroke()
            cr.arc(px,py,14,0,2*math.pi)
            cr.set_source_rgba(.02,.27,.55,.9)
            cr.fill_preserve()
            cr.set_source_rgb(1,1,1)
            cr.set_line_width(2)
            cr.stroke()
            cr.set_font_size(13)
            label={1000:'LS',1001:'RS'}.get(key,CONTROLS[key])
            cr.move_to(px-cr.text_extents(label)[2]/2,py+5)
            cr.show_text(label)

    def place(self,area,event):
        if not self.image or event.button!=1 or not hasattr(self,'rect'):
            return
        x,y,w,h=self.rect
        if x<=event.x<x+w and y<=event.y<y+h:
            key=int(self.keys.get_active_id())
            self.points[key]=[(event.x-x)/w,(event.y-y)/h]
            if key in STICKS:
                self.points[key].append(self.radius.get_value()/100)
                self.multi.set_active(True)
            area.queue_draw()

    def clear(self,*_):
        self.points.pop(int(self.keys.get_active_id()),None)
        self.area.queue_draw()

    def back(self,*_):
        self.image=None
        self.dialog.destroy()
        self.app.editor=None
        self.app.win.show()
        self.app.win.present()
        return True

    def start(self,*_):
        from gi.repository import Gtk
        if self.points.keys() & STICKS.keys() and not self.multi.get_active():
            self.status.set_text('含摇杆的方案需要勾选多点触摸')
            return
        if not self.save():
            return
        if self.target not in self.target.get_screen().get_windows():
            self.status.set_text('目标窗口已关闭')
            return
        from gi.repository import GdkX11
        stamp=Gtk.get_current_event_time() or GdkX11.x11_get_server_time(self.dialog.get_window())
        self.target.activate(stamp)
        self.app.start(None,None,(self.target,self.points,self.multi.get_active()))
        if self.app.mapping:
            self.image=None
            self.dialog.destroy()
            self.app.editor=None
        else:
            self.status.set_text(self.app.message.get_text())
