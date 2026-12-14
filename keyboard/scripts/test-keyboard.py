import runpy,sys,subprocess,time,tempfile
from pathlib import Path
import os
assert b'linux,dummy-virt' in Path('/proc/device-tree/compatible').read_bytes()
m=runpy.run_path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin/dds-keyboard',run_name='ddstest')
Gtk=m['Gtk']
app=m['Board']()
assert app.register(None) and not app.get_is_remote()
probe=Gtk.Window(title='DDS Keyboard Test')
probe.set_default_size(480,150)
entry=Gtk.Entry()
probe.add(entry)
probe.move(300,170)
probe.show_all()
probe.present()
entry.grab_focus()
def drain(t=.35):
    end=time.monotonic()+t
    while time.monotonic()<end:
        while Gtk.events_pending():Gtk.main_iteration_do(False)
        time.sleep(.01)
def buttons(w):
    if isinstance(w,Gtk.Button):yield w
    elif isinstance(w,Gtk.Container):
        for v in w.get_children():yield from buttons(v)
def press(name):
    b=next(b for b in buttons(app.win) if b.get_label()==(name.upper() if len(name)==1 else name))
    b.clicked()
    drain(.1)
drain(.8)
app.activate()
drain()
assert not set(m['modes']+tuple(m['styles'])) & {w.get_label() for w in buttons(app.win)}
app.gear.clicked()
drain()
assert app.settings and entry.has_focus()
assert any(w.get_label()=='带壳截图' for w in buttons(app.win))
assert tuple(app.win.get_size())==(960,720)
for label in ('KDE','Android','3DS','触摸板','键盘','共存'):
    next(w for w in buttons(app.win) if w.get_accessible().get_name()==label).clicked()
    drain(.15)
    assert label in (app.mode,app.theme)
    assert tuple(app.win.get_size())==(960,720)
press('完成')
drain()
assert not app.settings and app.mode=='共存' and app.theme=='3DS'
key=next(w for w in buttons(app.win) if w.get_label()=='Q')
kw,kh=key.get_allocated_width(),key.get_allocated_height()
print('DDS_GEAR_OK',kw,kh,flush=True)
assert .9<kw/kh<1.2 and app.pad.get_allocated_height()>=200
for theme in m['styles']:
    app.switch('theme',theme)
    for mode in m['modes']:
        app.switch('mode',mode)
        drain(.13)
        print(theme,mode,*app.win.get_position(),*app.win.get_size(),flush=True)
        assert tuple(app.win.get_position())==(120,720) and tuple(app.win.get_size())==(960,720)
        assert entry.has_focus()
app.switch('mode','键盘')
drain()
app.im('-c')
for k in 'dds':press(k)
assert entry.get_text()=='dds',entry.get_text()
press('EN')
drain(.4)
print('IME',app.im('-n'),flush=True)
for k in 'nihao':press(k)
drain()
print('CANDIDATE_COUNT',len(app.panel.data[0]),flush=True)
assert app.panel.data[0][0]=='你好'
assert app.next.get_sensitive()
first=app.panel.data[0]
app.next.clicked()
drain(.4)
assert app.prev.get_sensitive() and app.panel.data[0]!=first
app.prev.clicked()
drain(.4)
assert app.panel.data[0]==first
print('DDS_PAGE_OK')
app.slots[0].clicked()
drain()
print('typed',entry.get_text(),flush=True)
assert entry.get_text()=='dds你好'
app.tool_page('pen')
drain()
assert tuple(app.win.get_size())==(960,720)
u,v=app.paper.translate_coordinates(app.win,0,0)
for line in [[(105,115),(375,110)],[(235,115),(234,392)],[(65,395),(450,385)]]:
    for x,y in line:app.surface.frame({11:(u+x,v+y)})
    app.surface.frame({})
assert '工' in app.words[:7],app.words
app.choose_word(app.words.index('工'))
drain()
assert entry.get_text()=='dds你好工',entry.get_text()
app.tool_page('voice')
drain()
assert tuple(app.win.get_size())==(960,720) and app.recording is None
app.tool_page(None)
drain()
print('DDS_PEN_INSERT_OK')
app.switch('mode','共存')
assert app.pad and not app.pad.get_child()
assert not {'左键','右键','拖动'} & {w.get_label() for w in buttons(app.win)}
surface=app.surface
surface.track({1:(0,0)})
surface.track({1:(50/1.65,20/1.65)})
surface.track({})
drain()
assert 'X=650' in subprocess.check_output(['xdotool','getmouselocation','--shell'],text=True)
calls=[]
app.chord=lambda x:calls.append(x)
app.pointer.click=lambda x:calls.append(x)
surface.lasttap=0
for points in [
   [{1:(40,100),2:(80,100)}],
   [{1:(40,100),2:(80,100)},{1:(40,136),2:(80,136)}],
   [{1:(60,100),2:(120,100)},{1:(20,100),2:(160,100)}],
   [{1:(100,100),2:(200,100),3:(300,100)},{1:(10,100),2:(110,100),3:(210,100)}]]:
    for pt in points:surface.track(pt)
    surface.track({})
assert calls==[3,4,'ctrl+plus','alt+Tab'],calls
print('DDS_GESTURES_OK')
b=next(w for w in buttons(app.win) if w.get_label()=='Meta')
x,y=b.translate_coordinates(app.win,5,5)
app.launcher=lambda:calls.append('launcher')
surface.frame({10:(x,y)})
surface.frame({})
assert calls[-1]=='launcher'
print('DDS_META_DISPATCH_OK')
s=app.sticks
s.typing=True
s.step(.01)
assert all(s.focus) and s.focus[0]!=s.focus[1]
old=app.key
selected=[]
app.key=selected.append
for code in [312,313]:
    for val in [1,1,0]:s.event_in(1,code,val)
assert len(selected)==2 and selected[0]!=selected[1],selected
app.key=old
s.typing=False
s.reset()
s.mouse=True
events=[]
app.pointer.button=lambda b,v,**kw:events.append((b,v))
app.pointer.click=lambda b,**kw:events.append(b)
for k in (310,311):
    for val in (1,0):s.event_in(1,k,val)
s.event_in(3,4,-16384)
s.step(.05)
s.step(.05)
assert events==[(1,1),(1,0),(3,1),(3,0),4],events
s.mouse=False
print('DDS_STICKS_OK')
app.activate()
drain()
assert not app.win
assert m['load']()==('Android','共存')
print('DDS_KEYBOARD_OK')
# Simulate just the DSI layout check on the isolated QEMU display.
frame=runpy.run_path('/usr/local/bin/dds-frame')
original=runpy.run_path
def fake_panels(path,*args,**kwargs):
    module=original(path,*args,**kwargs)
    if path=='/usr/local/bin/dds-capture':module['ready']=lambda:True
    return module
runpy.run_path=fake_panels
try:
    import cairo
    file=frame['capture']()
    shot=cairo.ImageSurface.create_from_png(str(file))
    assert (shot.get_width(),shot.get_height())==(1680,1856)
    assert shot.get_data()[3]==0 and (file.stat().st_mode&0o777)==0o600
    print('DDS_FRAME_OK')
finally:runpy.run_path=original
