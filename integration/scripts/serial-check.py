"""Local Debian hardware diagnostics via the dedicated DDSDEB USB serial port."""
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
send(b"unset HISTFILE; export DISPLAY=:0 TERM=dumb; echo DDS-START; findmnt -n -o SOURCE,FSTYPE /; dds-report; xrandr --current | grep connected; ps -eo comm | grep -E 'xfce|fcitx|onboard|Xorg'; echo DDS-$((20+22))-DONE")
result=wait(b'DDS-42-DONE',60)
send(b'exit')
time.sleep(.4)
os.close(fd)
print(result.replace(pw,b'***').decode(errors='replace'))
