"""Only use test patterns. X11 input is allowed only in QEMU or the private Xvfb test display."""
import os,sys,runpy,time,subprocess,tempfile,json
from pathlib import Path
m=runpy.run_path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin/dds-capture',run_name='ddscaptest')
Gtk,GLib=m['Gtk'],m['GLib']
env=m['start'].__globals__
layout=m['layout']
fixture='DSI-1 connected primary 1200x720+0+0\nDSI-2 connected 960x720+120+720\n'
assert layout(fixture+'DP-1 connected 1920x1080+1200+0')
assert not layout(fixture+'DP-1 connected 1920x1080+0+0')
assert not layout(fixture.replace('+120+','+0+'))
guest=b'linux,dummy-virt' in Path('/proc/device-tree/compatible').read_bytes()
if '--vfb' in sys.argv:
    assert os.environ['DISPLAY']==':97'
    assert Path(os.environ['XAUTHORITY']).resolve().is_relative_to('/run/dds-capture-vfb')
    pid=int(Path('/tmp/.X97-lock').read_text())
    assert Path(f'/proc/{pid}/exe').resolve()==Path('/run/dds-capture-vfb/usr/bin/Xvfb')
    guest=True
def drain(t):
    end=time.monotonic()+t
    while time.monotonic()<end:
        while Gtk.events_pending():Gtk.main_iteration_do(False)
        time.sleep(.02)
def verify(path,scope,video):
    assert m['valid'](path)
    assert path.stat().st_mode&0o777==0o600
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',path]))['streams']
    w,h=m['regions'][scope][2:]
    assert len(streams)==1 and (streams[0]['width'],streams[0]['height'])==(w,h)
    assert streams[0]['codec_name']==('h264' if video else 'png')
    if video:assert int(streams[0]['duration'].split('.')[0])>=1
    frame=subprocess.check_output(['ffmpeg','-v','error','-i',path,'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
    def pixel(x,y):
        i=(w*y+x)*3
        return tuple(frame[i:i+3])
    if guest:
        if scope!='下屏':assert pixel(600,360)[0]>220,pixel(600,360)
        if scope!='上屏':assert pixel(w//2,h-360)[2]>220,pixel(w//2,h-360)
    if scope=='双屏':
        for x in (50,1150):assert max(pixel(x,1000))<10,pixel(x,1000)
    print('DDS_CAPTURE_OK',w,h,streams[0]['codec_name'],path.stat().st_size,flush=True)
if guest:
    windows=[]
    def paint(w,ctx,c):
        ctx.set_source_rgb(*c)
        ctx.paint()
        return True
    for y,c in [(0,(1,0,0)),(720,(0,0,1))]:
        win=Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_default_size(1200,720)
        win.move(0,y)
        css=Gtk.CssProvider()
        css.load_from_data(b'window {background: '+(b'red' if y==0 else b'blue')+b';}')
        win.get_style_context().add_provider(css,800)
        win.show_all()
        windows.append(win)
    drain(.6)
    env['ready']=lambda:True
else:
    print('session ready',m['ready'](),flush=True)
    build=m['command']
    os.environ['DISPLAY']=':99991'
    def synthetic(scope,video,output,seconds):
        args=build(scope,video,output,seconds)
        a=args.index('x11grab')
        b=args.index('-an')
        w,h=m['regions'][scope][2:]
        args[a:b]=['lavfi','-i',f'testsrc2=size={w}x{h}:rate=24']
        assert 'x11grab' not in args and len([x for x in args if x=='-i'])==1
        return args
    env['command']=synthetic
    assert m['start'].__globals__['command'] is synthetic
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    for video in (False,True):
        for scope in m['regions']:
            p,path=m['start'](scope,video,root,2)
            try:assert p.wait(22)==0
            finally:m['stop'](p)
            verify(path,scope,video)
    if guest:
        for w in windows:w.destroy()
        os.environ['HOME']=d
        app=m['Capture']()
        assert app.register(None) and not app.get_is_remote()
        app.activate()
        drain(.4)
        x,y=app.win.get_position()
        w,h=app.win.get_size()
        assert 120<=x and x+w<=1080 and 720<=y and y+h<=1440,(x,y,w,h)
        app.begin(None,True)
        app.close()
        assert not app.pending and not app.proc
        app.begin(None,True)
        drain(5)
        assert app.proc and app.proc.poll() is None and not app.win.get_visible()
        app.activate()
        drain(.15)
        assert app.win.get_visible()
        env['ready']=lambda:False
        drain(1)
        assert not app.proc and m['valid'](app.path)
        print('DDS_CAPTURE_GUARD_OK')
        env['ready']=lambda:True
        app.begin(None,False)
        drain(5)
        assert not app.proc and m['valid'](app.path) and app.path.suffix=='.png'
        print('DDS_CAPTURE_TIMER_OK')
