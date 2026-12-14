#!/usr/bin/env python3
"""Select the RG DDS boot target from a USB CDC ACM host without pyserial."""
import argparse,glob,os,select,sys,termios,time,tty,hashlib
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('target',choices=['android','linux','kexec','console','usb','usb-sd'])
p.add_argument('--port',help='serial device path')
p.add_argument('--timeout',type=int,default=60)
p.add_argument('--rootfs',type=Path,default=Path(__file__).absolute().parents[1]/'out/dds-root.ext4.zst')
a=p.parse_args()
if a.target in ('usb','usb-sd'):
    stream=str(a.rootfs)=='-'
    payload=sys.stdin.buffer if stream else a.rootfs.open('rb')
    if not stream:
        size=os.fstat(payload.fileno()).st_size
        if not 64<=size<=1024**3 or payload.read(4)!=bytes.fromhex('28b52ffd'):
            sys.exit('Expected a zstd-compressed DDS_ROOT ext4 image (up to 1 GiB compressed)')
        payload.seek(0)
        digest=hashlib.file_digest(payload,'sha256').hexdigest()
        payload.seek(0)
        print(f'{size/2**20:.1f} MiB, SHA256 {digest}',flush=True)
    if a.target=='usb-sd':print('Install dds-kde.ext4 on SD. Confirm on device after upload.',flush=True)

def send_all(port,data):
    view=memoryview(data)
    while view:
        if not select.select([],[port],[],15)[1]:sys.exit('USB write timeout')
        try: n=os.write(port,view[:65536])
        except BlockingIOError: continue
        if n<=0:sys.exit('Disconnected during transfer')
        view=view[n:]

pending=b''
def wait_for(port,marker,seconds):
    global pending
    end=time.monotonic()+seconds
    data=pending
    while time.monotonic()<end:
        if marker in data:
            pending=data.split(marker,1)[1]
            return
        if not select.select([port],[],[],.5)[0]:continue
        part=os.read(port,2048)
        if not part:sys.exit('USB disconnected before '+marker.decode())
        data=(data+part)[-4096:]
        if b'DDS ERROR' in data:sys.exit('Device rejected rootfs')

    sys.exit('Timeout waiting for '+marker.decode())

def upload(port):
    send_all(port,b'DDS2\n' if stream else f'DDS1 {size} {digest}\n'.encode())
    wait_for(port,b'DDS READY',10)
    sha=hashlib.sha256()
    count=0
    last=-1
    while data:=payload.read(256*1024):
        count+=len(data)
        if count>1024**3:sys.exit('Compressed image exceeds 1 GiB')
        if stream:
            sha.update(data)
            send_all(port,len(data).to_bytes(4,'big'))
        send_all(port,data)
        tick=count//(8*2**20) if stream else count*20//size
        if tick!=last:
            print(f'{count/2**20:.1f} MiB'+('' if stream else f' / {size/2**20:.1f} MiB  {count*100//size}%'),flush=True)
            last=tick
    if stream:
        send_all(port,bytes(4)+sha.hexdigest().encode())
        print(f'{count/2**20:.1f} MiB sent',flush=True)
    if a.target=='usb-sd':
        wait_for(port,b'DDS CONFIRM SD',180)
        print('Power to install, volume to cancel (60 s)',flush=True)
        wait_for(port,b'DDS SD OK',1200)
        print('SD verified and unmounted.')
    else:
        wait_for(port,b'DDS VERIFIED rootfs',180)
        print('Verified and decompressed in RAM.')
deadline=time.monotonic()+a.timeout
sent=False
fd=None
while time.monotonic()<deadline:
    ports=[a.port] if a.port else glob.glob('/dev/cu.usbmodem*')+glob.glob('/dev/ttyACM*')
    if len(ports)>1: sys.exit('Multiple ports, specify --port: '+', '.join(ports))
    if ports:
        try:
            fd=os.open(ports[0],os.O_RDWR|os.O_NONBLOCK|os.O_NOCTTY)
            tty.setraw(fd)
            buf=b''
            if a.target=='console':
                if not a.port and 'DDSDEB' not in ports[0]:
                    sys.exit('Specify --port for the Debian console')
                os.close(fd)
                os.execvp('screen',['screen',ports[0],'115200'])
            while time.monotonic()<deadline:
                if not select.select([fd],[],[],.5)[0]: continue
                part=os.read(fd,1024)
                if not part: break
                buf=(buf+part)[-256:]
                if sent and b'DDS OK '+a.target.encode()+b'\r\n' in buf:
                    print('DDS accepted',a.target,'on',ports[0])
                    if a.target in ('usb','usb-sd'): upload(fd)
                    sys.exit(0)
                if not sent and b'DDS  [a] Android  [l] Linux  [k] kexec Linux' in buf:
                    # Leading CR terminates any partial line echoed during enumeration.
                    data=b'\r'+(b's' if a.target=='usb-sd' else a.target[0].encode('ascii'))+b'\r'
                    if b'[clock]' in buf and a.target in ('usb','usb-sd','linux'):
                        data=data[:-1]+f' {int(time.time())}\r'.encode()
                    if os.write(fd,data)!=len(data): sys.exit('Short USB write')
                    sent=True
                    deadline=min(deadline,time.monotonic()+3)
                    buf=b''
        except OSError as exc:
            if sent: sys.exit(f"USB transfer interrupted: {exc}")
        finally:
            if fd is not None:
                try: os.close(fd)
                except OSError: pass
                fd=None
    time.sleep(.1)
if sent: sys.exit('Command sent but no acknowledgement received')
sys.exit('DDS boot menu not detected before timeout')
