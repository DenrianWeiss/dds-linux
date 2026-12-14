#!/usr/bin/python3
"""Touch-only capable first-boot client. No elevated privileges or saved password."""
import gi,json,sys,time,os
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
from gi.repository import Gtk,Gdk,GLib
GB=1<<30
css=Gtk.CssProvider()
css.load_from_data(b"""
* {font-family:"Noto Sans CJK SC",sans-serif;color:#203e51;font-size:22px;}
window {background:#eef5f8;}
#bottom {background:#ccdde6;}
#title {font-size:38px;font-weight:700;}
#small {color:#547486;font-size:18px;}
#brand {font-size:19px;letter-spacing:2px;font-weight:700;color:#008678;}
#notice {color:#925103;font-size:20px;}
#card {background:#fff;border:1px solid #d7e4eb;border-radius:22px;}
entry {background:#f4f8fa;color:#193049;box-shadow:none;border:2px solid #d4e3ea;border-radius:12px;min-height:47px;padding:0 12px;}
entry:focus {border-color:#00a08c;}
button {background:#fff;border-radius:12px;border:1px solid #b4cbd6;box-shadow:0 3px #a3bdcb;padding:3px 12px;min-height:46px;}
button:active {background:#b9f3ea;box-shadow:none;}
button#action {background:#008f82;border-color:#008f82;box-shadow:0 3px #00665e;}
button#action label {color:#fff;font-weight:700;}
button#soft {background:#e3edf3;}
button:disabled {opacity:.55;}
#bottom button label {font-size:28px;}
#bottom button#soft label {font-size:22px;}
progressbar trough {background:#e3edf3;border:0;border-radius:14px;min-height:28px;}
progressbar progress {background:#009889;border:0;border-radius:14px;min-height:28px;}
#metric {font-size:35px;font-weight:700;}
#percent {font-size:64px;font-weight:700;color:#008678;}
#value {font-size:26px;font-weight:700;color:#007c70;}
""")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,900)
def box(vertical=False,gap=12):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=gap)
def add(parent,child,expand=False):
    parent.pack_start(child,expand,True,0)
    return child
def label(text,name=''):
    w=Gtk.Label(label=text,xalign=0)
    if name:w.set_name(name)
    return w
def button(title,fn,style=''):
    w=Gtk.Button(label=title)
    w.set_can_focus(False)
    if style:w.set_name(style)
    w.connect('clicked',lambda *_:fn())
    return w
def window(name,x,y,w,h):
    win=Gtk.Window(title=name)
    win.set_decorated(False)
    win.set_resizable(False)
    win.set_default_size(w,h)
    win.move(x,y)
    return win
def send(**data):
    print(json.dumps(data),flush=True)
class Setup:
    def __init__(self):
        self.data=json.loads(sys.stdin.readline())
        self.upper=window('DDS Setup',0,0,1200,720)
        self.lower=window('DDS Keys',120,720,960,720)
        self.lower.set_name('bottom')
        self.lower.set_accept_focus(False)
        self.lower.set_focus_on_map(False)
        self.shift=self.symbols=self.busy=False
        self.digits=None
        self.upper.connect('key-press-event',self.number_key)
        self.fields=[]
        self.active=0
        self.review=False
        self.keybox=box(True,12)
        self.keybox.set_border_width(18)
        self.lower.add(self.keybox)
        self.main=box(True,12)
        self.main.set_border_width(32)
        self.stack=Gtk.Stack()
        self.upper.add(self.stack)
        self.stack.add_named(self.main,'form')
        self.buffer=b''
        self.progress_page()
        head=add(self.main,box())
        add(head,Gtk.Box(),True)
        add(head,label('首次设置','small'))
        add(self.main,label('设置你的掌机','title'))
        card=add(self.main,box(True,12),True)
        card.set_name('card')
        form=add(card,box(True,10),True)
        form.set_border_width(20)
        for i,(title,hint) in enumerate([('用户名','英文小写字母开头'),('密码','留空保留原密码'),('确认密码','再次输入新密码')]):
            row=add(form,box())
            name=add(row,label(title))
            name.set_size_request(160,-1)
            entry=add(row,Gtk.Entry(),True)
            entry.set_max_length(31 if i==0 else 96)
            entry.set_visibility(i==0)
            entry.set_placeholder_text(hint)
            entry.connect('focus-in-event',self.focus,i)
            entry.connect('activate',lambda e:self.next())
            self.fields.append(entry)
        add(form,Gtk.Separator())
        r=add(form,box())
        self.kind=add(r,label(''),True)
        self.value=add(r,label('','value'))
        self.adjust=add(form,box())
        self.adjust.set_homogeneous(True)
        for text,fn in [('保持原容量',lambda:self.choose(self.low)),('− 1 GiB',lambda:self.step(-1)),('+ 1 GiB',lambda:self.step(1)),('16 GiB',lambda:self.choose(16*GB)),('最大容量',lambda:self.choose(self.high))]:
            b=add(self.adjust,button(text,fn),True)
            if text=='16 GiB':self.sixteen=b
        self.manual=add(self.adjust,button('手动输入',self.number_pad,'soft'),True)
        self.hint=add(form,label('','small'))
        self.hint.set_ellipsize(3)
        self.notice=add(self.main,label('','notice'))
        self.notice.set_ellipsize(3)
        actions=add(self.main,box())
        self.back=add(actions,button('返回修改',self.cancel,'soft'))
        self.back.set_no_show_all(True)
        self.back.get_child().show()
        add(actions,label(''),True)
        self.go=add(actions,button('下一步',self.submit,'action'))
        self.go.set_size_request(260,60)
        self.reset()
        self.keys()
        self.lower.show_all()
        self.upper.show_all()
        self.upper.get_window().focus(Gdk.CURRENT_TIME)
        self.pick(0)
        GLib.io_add_watch(sys.stdin,GLib.IO_IN|GLib.IO_HUP,self.reply)
        self.upper.connect('delete-event',lambda *_:True)
        self.lower.connect('delete-event',lambda *_:True)
    def progress_page(self):
        page=box(True,24)
        page.set_border_width(44)
        self.stack.add_named(page,'work')
        head=add(page,box())
        add(head,Gtk.Box(),True)
        self.elapsed=add(head,label('','small'))
        self.phase=add(page,label('','title'))
        panel=add(page,box(True,20),True)
        panel.set_name('card')
        inner=add(panel,box(True,22),True)
        inner.set_border_width(36)
        line=add(inner,box(),True)
        self.percent=add(line,label('','percent'),True)
        self.range=add(line,label('','value'))
        self.bar=add(inner,Gtk.ProgressBar())
        self.metrics=add(inner,box(),True)
        self.metrics.set_homogeneous(True)
        self.values=[]
        for text in ('已写入 / 新增容量','写入速度','预计写入剩余时间'):
            col=add(self.metrics,box(True,6),True)
            col.set_valign(Gtk.Align.CENTER)
            add(col,label(text,'small'))
            self.values.append(add(col,label('—','metric')))
        self.note=add(page,label('请保持供电，不要拔卡或关机。','notice'))
        self.timer=0
    @staticmethod
    def duration(seconds):
        h,r=divmod(int(seconds),3600)
        return f'{h:02d}:{r//60:02d}:{r%60:02d}'
    def tick(self):
        if not self.busy:
            self.timer=0
            return False
        now=time.monotonic()
        self.elapsed.set_text('已用时   '+self.duration(now-self.started))
        if self.written is None:
            self.bar.pulse()
        elif now-self.sample_time>4:
            self.values[1].set_text('等待写入')
            self.values[2].set_text('—')
        return True
    def progress(self,msg):
        self.phase.set_text(msg['progress'])
        self.written=msg.get('done')
        self.metrics.set_visible(self.written is not None)
        if self.written is None:
            self.percent.set_text('完成' if msg['progress'].startswith('设置完成') else '处理中')
            self.bar.pulse()
            return
        self.sample_time=time.monotonic()
        n,total=self.written,msg['total']
        self.bar.set_fraction(n/total)
        self.percent.set_text(f'{(n*1000//total)/10:.1f}%')
        self.values[0].set_text(f'{n/GB:.2f} / {total/GB:.2f} GiB')
        rate=msg['rate']
        self.values[1].set_text(f'{rate/1048576:.1f} MiB/s' if rate else '测速中')
        self.values[2].set_text(self.duration(msg['eta']) if msg['eta'] is not None else '估算中')
    def reset(self):
        info=self.data['info']
        self.fields[0].set_text(self.data['login'])
        self.low,self.high=info['current'],info['maximum']
        image=info['kind']=='file'
        self.kind.set_text('SD 卡系统文件' if image else 'SD 卡系统分区')
        self.hint.set_text(('只扩大 ext4 文件，至少预留 1 GiB 空间' if image else '只向后扩展 Linux 分区，保留分区起点')+f'   ·   最大 {self.high/GB:.2f} GiB')
        self.minimum=(self.low+GB-1)//GB
        self.maximum=self.high//GB
        self.manual.set_sensitive(self.minimum<=self.maximum)
        self.sixteen.set_sensitive(self.low<=16*GB<=self.high)
        self.choose(min(self.high,max(self.low,16*GB)) if image else self.high)
        self.notice.set_text('更改用户名时请设置新密码。完成后将自动重启。')
    def choose(self,n):
        self.goal=min(self.high,max(self.low,n))
        self.value.set_text(f'{self.low/GB:.2f}  →  {self.goal/GB:.2f} GiB')
    def step(self,d):
        n=((self.goal//GB+1) if d>0 else (self.goal-1)//GB)*GB
        self.choose(n)
    def number_pad(self):
        self.digits=''
        for w in [self.adjust,self.go]+self.fields:w.set_sensitive(False)
        for c in self.keybox.get_children():c.destroy()
        head=add(self.keybox,box())
        add(head,label('目标容量','brand'),True)
        add(head,label(f'可输入 {self.minimum} 至 {self.maximum} GiB 的整数','small'))
        self.display=add(self.keybox,label('','metric'))
        self.display.set_xalign(.5)
        for keys in [('1','2','3'),('4','5','6'),('7','8','9'),('清空','0','⌫')]:
            row=add(self.keybox,box(),True)
            row.set_homogeneous(True)
            for k in keys:
                add(row,button(k,lambda k=k:self.number(k),'' if k.isdigit() else 'soft'),True)
        row=add(self.keybox,box(),True)
        row.set_homogeneous(True)
        add(row,button('取消',lambda:self.number('取消'),'soft'),True)
        self.ok=add(row,button('确定',lambda:self.number('确定'),'action'),True)
        self.number('清空')
        self.keybox.show_all()
    def number_key(self,win,event):
        if self.digits is None:return False
        key=Gdk.keyval_name(event.keyval) or ''
        if key.startswith('KP_'):key=key[3:]
        self.number({'Return':'确定','Enter':'确定','Escape':'取消','BackSpace':'⌫','Delete':'清空'}.get(key,key))
        return True
    def number(self,k):
        if self.digits is None:return
        if k in ('确定','取消'):
            if k=='确定':
                n=int(self.digits or '0')
                if not self.minimum<=n<=self.maximum:return
                self.choose(n*GB)
            self.digits=None
            self.keys()
            for w in [self.adjust,self.go]+self.fields:w.set_sensitive(True)
            self.pick(self.active)
            return
        if k=='清空':self.digits=''
        elif k=='⌫':self.digits=self.digits[:-1]
        elif len(k)==1 and k in '0123456789':
            if len(self.digits)>=12:return
            self.digits=self.digits.lstrip('0')+k
        valid=self.minimum<=int(self.digits or '0')<=self.maximum
        self.ok.set_sensitive(valid)
        suffix='   超出范围' if self.digits and not valid else ''
        self.display.set_text((self.digits or '—')+' GiB'+suffix)
    def focus(self,w,e,i):
        if self.digits is not None:return False
        self.active=i
        self.caption.set_text(['用户名','密码','确认密码'][i])
        return False
    def pick(self,i):
        self.active=i
        self.fields[i].grab_focus()
        self.fields[i].set_position(-1)
        self.caption.set_text(['用户名','密码','确认密码'][i])
    def next(self):
        if self.active<2:self.pick(self.active+1)
        else:self.submit()
    def type(self,s):
        e=self.fields[self.active]
        sel=e.get_selection_bounds()
        if sel:
            e.delete_text(*sel)
            e.set_position(sel[0])
        i=e.get_position()
        if s is None:
            if not sel and i>0:e.delete_text(i-1,i);e.set_position(i-1)
        else:
            e.set_position(e.insert_text(s,i))
            if self.shift:self.toggle('shift')
    def toggle(self,k):
        setattr(self,k,not getattr(self,k))
        self.keys()
    def keys(self):
        for c in self.keybox.get_children():c.destroy()
        head=add(self.keybox,box())
        self.caption=add(head,label(['用户名','密码','确认密码'][self.active],'brand'),True)
        for i,t in enumerate(['用户名','密码','确认密码']):
            add(head,button(t,lambda i=i:self.pick(i),'soft'))
        letters=['1234567890','qwertyuiop','asdfghjkl','zxcvbnm_-']
        if self.symbols:letters=['!@#$%^&*()','[]{}<>+=/?',r"""|~.,;'"`""",'_-0123456']
        if self.shift:letters=[s.upper() for s in letters]
        for chars in letters:
            line=add(self.keybox,box(False,9),True)
            line.set_homogeneous(True)
            for ch in chars:add(line,button(ch,lambda v=ch:self.type(v)),True)
        row=add(self.keybox,box(),True)
        for t,fn,style in [('⇧',lambda:self.toggle('shift'),'action' if self.shift else 'soft'),('ABC' if self.symbols else '#+=',lambda:self.toggle('symbols'),'soft'),('空格',lambda:self.type(' '),''),('⌫',lambda:self.type(None),'soft'),('下一项',self.next,'action')]:
            add(row,button(t,fn,style),True)
        self.keybox.show_all()
    def lock(self,v):
        for w in self.fields+[self.lower,self.adjust]:w.set_sensitive(not v)
    def cancel(self):
        if not self.review:return
        self.review=False
        self.lock(False)
        self.back.hide()
        self.go.set_label('下一步')
        self.notice.set_text('完成后将自动重启。')
        self.pick(0)
    def submit(self):
        if self.busy or self.digits is not None:return
        login,pw,again=(w.get_text() for w in self.fields)
        if not self.review:
            if not login or pw!=again:
                self.notice.set_text('请填写用户名并确保两次密码相同')
                return
            self.review=True
            self.lock(True)
            self.back.show()
            self.go.set_label('应用并重启')
            self.notice.set_text('确认上方账号和容量。操作期间请勿拔卡或断电，重启后请选择 SD Boot。')
            return
        self.busy=True
        self.back.set_sensitive(False)
        self.go.set_sensitive(False)
        self.started=time.monotonic()
        self.range.set_text(self.value.get_text())
        self.progress(dict(progress='正在检查设置'))
        self.stack.set_visible_child_name('work')
        self.tick()
        if not self.timer:self.timer=GLib.timeout_add(200,self.tick)
        send(login=login,password=pw,bytes=self.goal)
    def reply(self,fd,flags):
        # Drain every complete frame, including adjacent phase changes in one read.
        chunk=os.read(sys.stdin.fileno(),65536)
        if not chunk:Gtk.main_quit();return False
        self.buffer+=chunk
        while b'\n' in self.buffer:
            msg,self.buffer=self.buffer.split(b'\n',1)
            self.update(json.loads(msg))
        return True
    def update(self,data):
        if 'error' in data:
            self.data=data
            self.busy=False
            self.stack.set_visible_child_name('form')
            self.back.set_sensitive(True)
            self.go.set_sensitive(True)
            self.cancel()
            self.reset()
            self.notice.set_text(data['error'])
        else:self.progress(data)
if __name__=='__main__':
    app=Setup()
    Gtk.main()
