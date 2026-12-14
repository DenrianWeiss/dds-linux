"""Verify RG DDS board button actions without sending keys."""
import runpy
keys=runpy.run_path('desktop/dds-buttons')
which=keys['which']
assert which(202,0.1)==['xdotool','key','XF86Back']
assert which(202,0.65)==['xdotool','key','super+d']
assert which(148,0.15)==['/usr/local/bin/dds-keyboard']
assert which(149,0.15)==['krunner']
assert which(310,0.5) is None and which(115,0.5) is None
assert all(a!=b for a,b in keys['KEYS'].values())
print('Board shortcut dispatch OK')
import os
def check_window(locked,window,app):
    def command(*args):
        if args[1]=='show-seat': return '1'
        if args[1]=='show-session':return f'Active=yes\nLockedHint={locked}\nUser={os.getuid()}'
        if args[1]=='-root':return '_NET_ACTIVE_WINDOW(WINDOW): window id # '+window+', 0x0'
        return app
    keys['allowed'].__globals__['command']=command
    return keys['allowed']()
assert check_window('no','0x0','')
assert not check_window('yes','0x0','')
assert not check_window('no','0x123','Dds-pad-test')
assert check_window('no','0x123','xfce4-panel')
print('Window focus, lock and test-panel checks OK')


assert which(202,.1,'Dds-control')==['/usr/local/bin/dds-control']
assert which(202,.7,'Dds-control')==which(202,.7)
assert which(148,.649)==which(148,.1)
assert which(148,.65)==['/usr/local/bin/dds-move']
move=runpy.run_path('desktop/dds-move')
a,b=(0,0,1200,720),(120,720,960,720)
assert move['destination']([a,b],a)==b
assert move['destination']([a,b],b)==a
assert move['destination']([a,b],(1200,0,1920,1080)) is None
assert move['destination']([a],a) is None
assert move['destination']([a,a],a) is None
assert move['centered'](b,a)==b
assert move['centered'](a,(200,800,600,400))==(300,160,600,400)
print('Internal display destination, fit and long press OK')

# Feed a repeat, long release, then short release through the event loop.
# Stub the event node and child processes so no host input is changed.
from unittest.mock import patch, Mock
import struct
readings=list(struct.pack('<qqHHi',sec,usec,1,148,val) for sec,usec,val in
            [(1,0,1),(1,500000,2),(2,0,0),(2,1000,0),(3,0,1),(3,50000,0)])
main=keys['main']
for locked,window,expected in [
    ('no','0x123',[['/usr/local/bin/dds-move','0x123'],which(148,.1)]),
    ('no','0x0',[which(148,.1)]),
    ('yes','0x123',[])]:
    check_window(locked,window,'XTerm')
    fake=Mock()
    with patch.dict(main.__globals__,device=lambda:123,assign=Mock(),
                    readkey=lambda fd,i:keys['KEYS'][i][0]), \
         patch('fcntl.flock'),patch('signal.signal'),patch('os.close'), \
         patch('os.read',side_effect=readings),patch('subprocess.Popen',fake):
        try: main()
        except StopIteration: pass
    assert [call.args[0] for call in fake.call_args_list]==expected
print('GPIO event replay, key repeats, focus pinning and session lock OK')
