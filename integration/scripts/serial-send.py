import shlex
"""Copy a file to the Debian RAM inbox via the dedicated DDSDEB USB serial port."""
import os,glob,tty,select,time,sys
from pathlib import Path
ports=glob.glob('/dev/cu.usbmodemDDSDEB*')
if len(ports)!=1:sys.exit('Expected one DDSDEB console')
login=Path('work/username').read_bytes().strip() if Path('work/username').exists() else b'dds'
fd=os.open(ports[0],os.O_RDWR|os.O_NOCTTY|os.O_NONBLOCK)
tty.setraw(fd)
def wait(marker,seconds=15):
 end=time.monotonic()+seconds
 data=b''
 while time.monotonic()<end:
  if not select.select([fd],[],[],.5)[0]:continue
  chunk=os.read(fd,65536)
  if not chunk:sys.exit('USB disconnected')
  data+=chunk
  if marker in data or (marker==b'rg-dds login:' and login+b'@rg-dds:' in data):return data
 sys.exit('Timeout waiting for '+str(marker))
def send(line):
 msg=line+b'\r'
 while msg:
  if not select.select([],[fd],[],8)[1]:sys.exit('USB timeout')
  n=os.write(fd,msg[:512])
  msg=msg[n:]
  time.sleep(.02)
send(b'')
pw=Path('work/password').read_bytes().strip()
if b'rg-dds login:' in wait(b'rg-dds login:',45):
    send(login)
    wait(b'Password:')
    send(pw)
    wait(b'$ ')
send(b"unset HISTFILE; export TERM=dumb; sudo -k; sudo -S -p 'DDS-%u-PASS' -v && echo OK-$((6*7))")
wait(b"DDS-"+login+b"-PASS")
send(pw)
wait(b'OK-42')
import hashlib,re
file=Path(sys.argv[1])
if not re.fullmatch('[a-zA-Z0-9_-][a-zA-Z0-9_.-]+',file.name):sys.exit('Invalid basename')
size=file.stat().st_size
with file.open('rb') as f:
 digest=hashlib.file_digest(f,'sha256').hexdigest()
 f.seek(0)
 path='/run/dds-inbox/'+file.name
 cmd=f"""set -e; umask 077; tmp=$(mktemp /dev/shm/dds.XXXXXXXX); orig=$(stty -g); trap 'stty "$orig"' EXIT; stty raw -echo; printf 'DDS-%s' RECEIVING; timeout --foreground {max(20,size//2000000)} head -c {size} >"$tmp"; stty "$orig"; echo "{digest}  $tmp" |sha256sum -c -; sudo -n install -d -m700 /run/dds-inbox; sudo -n install -m600 "$tmp" {path}; unlink "$tmp"; echo DDS-$((6*7))-STORED"""
 send(("bash -c "+shlex.quote(cmd)+"; echo DDS-$((20+22))-DONE").encode())
 wait(b'DDS-RECEIVING')
 last=-1
 while data:=f.read(256*1024):
  view=memoryview(data)
  while view:
   if not select.select([],[fd],[],15)[1]:sys.exit('USB stalled')
   try:n=os.write(fd,view[:65536])
   except BlockingIOError:continue
   if n<=0:sys.exit('Disconnected')
   view=view[n:]
  if f.tell()*10//size!=last:
   last=f.tell()*10//size
   print(str(last*10)+'%',flush=True)
 result=wait(b'DDS-42-DONE',100)
 send(b'exit')
 time.sleep(.4)
 if b'DDS-42-STORED' not in result:sys.exit('File verification failed')
 print(path,digest)
