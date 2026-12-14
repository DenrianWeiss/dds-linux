"""Run as desktop user. Create a silent sink and check live playback links."""
import os, sys, runpy, json, subprocess, time
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else '/usr/local/bin')
sys.path.insert(0,str(root))
import dds_audio as audio
mod=runpy.run_path(str(root/'dds-control'),run_name='ddstest')
Gtk=mod['Gtk']
app=mod['Panel']()
assert app.register(None) and not app.get_is_remote(), 'Close the quick controls first'
name='dds_audio_test_'+str(os.getpid())
def graph():
    return json.loads(audio.run('pw-dump'))
def active():
    return [obj for obj in graph() if obj.get('info',{}).get('props',{}).get('media.class')=='Stream/Output/Audio']
def links():
    streams={o['id'] for o in active() if o['info']['props'].get('node.name')==name+'_play'}
    return {o['info']['input-node-id'] for o in graph() if o['type'].endswith(':Link') and
            o['info']['output-node-id'] in streams and o['info']['state']=='active'}
def wait(fn):
    until=time.monotonic()+6
    while time.monotonic()<until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if fn(): return
        time.sleep(.08)
    raise RuntimeError('timeout at '+str(fn.__code__.co_firstlineno))
before=audio.snapshot()
speaker=before[1]
assert speaker and speaker.name=='dds_speaker' and before[2] is None and not active()
player=None
device=None
try:
    app.activate()
    win=app.get_active_window()
    combo=win.get_child().get_child_at(1,4)
    wait(lambda: combo.get_active_id()=='auto')
    print('Ready',win.get_size(),win.get_position(),combo.get_active_text(),flush=True)
    assert win.get_size()[0]<=960 and win.get_size()[1]<=720
    audio.run('pw-cli','create-node','adapter',
        '{ factory.name=support.null-audio-sink node.name='+name+' node.description=DDS-test media.class=Audio/Sink object.linger=true priority.session=100 audio.position=[ FL FR ] }')
    wait(lambda: name in audio.state()[0])
    device=audio.state()[0][name]
    wait(lambda: combo.set_active_id(name))
    wait(lambda: audio.state()[1]==device)
    with open('/dev/zero','rb') as silence:
        player=subprocess.Popen(['pw-cat','--playback','--raw','--rate=48000','--channels=2',
                '-P','{ node.name='+name+'_play }','-'],stdin=silence,stderr=subprocess.DEVNULL)
    wait(lambda: links()=={device.number})
    print('Virtual sink linked',flush=True)
    wait(lambda: combo.set_active_id('auto'))
    wait(lambda: audio.state()[2] is None and links()=={speaker.number})
    print('Follow default → DSP bridge',flush=True)
    wait(lambda: combo.set_active_id(name))
    wait(lambda: links()=={device.number})
    assert audio.state()[0].get(name)==device
    audio.run('pw-cli','destroy',str(device.number))
    wait(lambda: links()=={speaker.number})
    wait(lambda: combo.get_active_id() in ['missing','auto'])
    print('Unplug → DSP bridge',combo.get_active_text(),flush=True)
    try: audio.volume(device,0)
    except RuntimeError: pass
    else: raise AssertionError('stale volume write')
finally:
    if player:
        player.terminate()
        player.wait(timeout=3)
    if app.get_active_window(): app.get_active_window().close()
    nodes,_,configured=audio.state()
    if configured==name: audio.select(None)
    if name in nodes: audio.run('pw-cli','destroy',str(nodes[name].number))
wait(lambda: audio.snapshot()==before)
print('Default and speaker volume restored')
