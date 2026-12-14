#!/usr/bin/python3
"""Synthetic Bluetooth sink on private D-Bus and PipeWire. No radio or mic."""
import dbus, dbus.service, dbus.mainloop.glib
import os, socket, subprocess, sys, tempfile, time, struct
from pathlib import Path
from gi.repository import GLib
if len(sys.argv)==1:
    if os.geteuid()==0: raise SystemExit('Run as desktop user')
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(PATH='/usr/bin:/bin',HOME=tmp,XDG_RUNTIME_DIR=tmp,
                 XDG_CONFIG_HOME=tmp,XDG_STATE_HOME=tmp,PIPEWIRE_CONFIG_DIR='/usr/share/pipewire')
        Path(tmp,'wireplumber','wireplumber.conf.d').mkdir(parents=True)
        Path(tmp,'wireplumber','wireplumber.conf.d','dds.conf').write_text('''
wireplumber.profiles = {
  main = {
    monitor.bluez.seat-monitoring = disabled
    monitor.bluez-midi = disabled
    monitor.alsa = disabled
    monitor.alsa-midi = disabled
    monitor.v4l2 = disabled
    monitor.libcamera = disabled
  }
}
monitor.bluez.properties = { bluez5.roles = [ a2dp_source ] bluez5.codecs = [ sbc ] }
''')
        sys.exit(subprocess.call(['dbus-run-session','--','python3','-u',str(Path(__file__).resolve()),'private'],env=env,cwd=tmp))
assert sys.argv[1:]==['private'] and os.getcwd()==os.environ['XDG_RUNTIME_DIR'] and os.getcwd().startswith('/tmp/tmp')
os.environ['DBUS_SYSTEM_BUS_ADDRESS']=os.environ['DBUS_SESSION_BUS_ADDRESS']
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus=dbus.SessionBus()
bluez=dbus.service.BusName('org.bluez',bus=bus,do_not_queue=True)
A='/org/bluez/hci9'
D=A+'/dev_02_00_00_00_00_22'
T=D+'/sep1/fd0'
SINK='0000110b-0000-1000-8000-00805f9b34fb'
SOURCE=SINK.replace('110b','110a')
ENDPOINT='org.bluez.MediaEndpoint1'
TRANSPORT='org.bluez.MediaTransport1'
config=dbus.ByteArray(bytes.fromhex('11150235'))
tx,rx=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
rx.setblocking(False)
loop=GLib.MainLoop()
children=[]
packets=[]
sbc=bytearray()
def start(*args):
    children.append(subprocess.Popen(args,stdin=subprocess.DEVNULL))
def fail(error):
    print('Error',error)
    loop.quit()
def configure(sender):
    remote=bus.get_object(sender,'/MediaEndpoint/A2DPSource/sbc',introspect=False)
    props=dict(Device=dbus.ObjectPath(D),UUID=SOURCE,State='idle',Codec=dbus.Byte(0),Configuration=config)
    remote.SetConfiguration(dbus.ObjectPath(T),props,dbus_interface=ENDPOINT,signature='oa{sv}',
           reply_handler=lambda: print('Configured A2DP SBC 48 kHz'),error_handler=fail)
    return False
class Manager(dbus.service.Object):
    @dbus.service.method('org.freedesktop.DBus.ObjectManager',out_signature='a{oa{sa{sv}}}')
    def GetManagedObjects(self):
        adapter=dict(Address='02:00:00:00:00:11',Alias='DDS virtual adapter',Powered=True,UUIDs=[SOURCE])
        device=dict(Adapter=dbus.ObjectPath(A),Address='02:00:00:00:00:22',Alias='DDS test headphones',
                    Name='DDS test headphones',Class=dbus.UInt32(0x240418),Paired=True,Trusted=True,
                    Connected=True,ServicesResolved=True,UUIDs=[SINK])
        return {A:{'org.bluez.Adapter1':adapter,'org.bluez.Media1':{'SupportedUUIDs':[SOURCE]}},
                D:{'org.bluez.Device1':device}}
class Adapter(dbus.service.Object):
    @dbus.service.method('org.bluez.Media1',in_signature='oa{sv}',sender_keyword='sender')
    def RegisterApplication(self,path,options,sender=None):
        print('Registered',path)
        GLib.timeout_add(250,configure,sender)
class Transport(dbus.service.Object):
    @dbus.service.method(TRANSPORT,out_signature='hqq')
    def Acquire(self):
        print('Acquire')
        return dbus.types.UnixFd(tx.fileno()),672,672
    @dbus.service.method(TRANSPORT)
    def Release(self): pass
objects=[Manager(bluez,'/'),Adapter(bluez,A),Transport(bluez,T)]
def receive(*args):
    pkt=rx.recv(4096)
    assert len(pkt)>13 and pkt[0]>>6==2 and pkt[13]==0x9c and pkt[12]&15
    packets.append(struct.unpack('!HI',pkt[2:8])+(pkt[12]&15,))
    sbc.extend(pkt[13:])
    if len(packets)>=60:
        loop.quit()
        return False
    return True
def play():
    start('ffmpeg','-nostdin','-loglevel','error','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','5','silent.wav')
    GLib.timeout_add(500,lambda: start('pw-play','silent.wav'))
    return False
GLib.io_add_watch(rx,GLib.IO_IN,receive)
GLib.timeout_add_seconds(13,loop.quit)
try:
    start('pipewire')
    GLib.timeout_add(350,lambda:start('wireplumber'))
    GLib.timeout_add(3000,lambda:start('wpctl','status'))
    GLib.timeout_add(3500,play)
    loop.run()
finally:
    for p in reversed(children):
        if p.poll() is None:
            p.terminate()
            try: p.wait(2)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
assert len(packets)==60,len(packets)
for (seq,ts,count),(next_seq,next_ts,_) in zip(packets,packets[1:]):
    assert (next_seq-seq)%65536==1 and (next_ts-ts)%2**32==128*count
raw=subprocess.check_output(['ffmpeg','-v','error','-f','sbc','-i','pipe:0','-f','s16le','pipe:1'],input=sbc)
assert len(raw)==sum(n for _,_,n in packets)*128*4 and not any(raw)
print('PASS',len(packets),'RTP packets',len(raw)//4,'silent stereo samples')
