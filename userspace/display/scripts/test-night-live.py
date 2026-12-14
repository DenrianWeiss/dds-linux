#!/usr/bin/python3
"""Run inside the local DDS graphical session after saving work and reloading Xorg."""
import subprocess,time,signal

def read(panel):
    return int(subprocess.check_output(['dds-night',panel,'status'],text=True,timeout=3))

panels=('DSI-1','DSI-2')
old=tuple(map(read,panels))
def stop(*_):
    raise InterruptedError()
for sig in (signal.SIGHUP,signal.SIGINT,signal.SIGTERM):
    signal.signal(sig,stop)
try:
    for p in panels:
        subprocess.run(['dds-night',p,'65'],check=True,timeout=4)
        print('PCC',p,tuple(map(read,panels)),flush=True)
        time.sleep(3)
    assert tuple(map(read,panels))==(65,65)
    time.sleep(4)
finally:
    failed=[]
    for p,n in zip(panels,old):
        try:subprocess.run(['dds-night',p,str(n)],check=True,timeout=4)
        except (OSError,subprocess.SubprocessError):failed.append(p)
    print('restored',tuple(map(read,panels)),flush=True)
    assert not failed and tuple(map(read,panels))==old
print('DDS_PCC_LIVE_READBACK_OK')
