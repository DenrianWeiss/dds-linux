"""Verify the evdev mirror against SDL, without touching the desktop keyboard."""
import ctypes as c,os,time,struct,fcntl
s=c.CDLL('libSDL2-2.0.so.0')
s.SDL_GameControllerOpen.restype=c.c_void_p
s.SDL_JoystickNameForIndex.restype=c.c_char_p
assert s.SDL_Init(0x2000)==0
names=[s.SDL_JoystickNameForIndex(i) for i in range(s.SDL_NumJoysticks())]
assert names.count(b'RG DDS Rumble')==1 and b'retrogame_joypad' not in names
p=c.c_void_p(s.SDL_GameControllerOpen(names.index(b'RG DDS Rumble')))
assert p.value and s.SDL_GameControllerHasRumble(p)
fd=os.open('/dev/input/by-path/platform-soc:singleadc_joypad-event-joystick',os.O_RDWR)
assert fcntl.ioctl(fd,0x80084502,bytes(8))==struct.pack('4H',3,0x484b,0x1101,256)
def emit(t,k,v):
 os.write(fd,struct.pack('<qqHHi24x',0,0,t,k,v))
 time.sleep(.045)
 s.SDL_PumpEvents()
def check(t,k,v,fn,expected,tol=0):
 try:
  emit(t,k,v)
  result=fn()
  if tol:print(k,v,result)
  assert abs(result-expected)<=tol,(t,k,v,result,expected)
 finally:
  emit(t,k,0)
 assert abs(fn())<32,(k,fn())
for k,b in [(304,0),(305,1),(307,2),(308,3),(310,9),(311,10),(317,7),(318,8),(314,4),(315,6)]:
 check(1,k,1,lambda:s.SDL_GameControllerGetButton(p,b),1)
print('ABXY L1 R1 L3 R3 select start OK')
for k,val,b in [(16,-1,13),(16,1,14),(17,-1,11),(17,1,12)]:
 check(3,k,val,lambda:s.SDL_GameControllerGetButton(p,b),1)
print('hat OK')
for k,axis in [(312,4),(313,5)]:
 check(1,k,1,lambda:s.SDL_GameControllerGetAxis(p,axis),32767)
print('both triggers OK')
for k,axis in [(0,0),(1,1),(3,2),(4,3)]:
 for val in (15000,-15000):
  check(3,k,val,lambda:s.SDL_GameControllerGetAxis(p,axis),2*val,4)
print('stick directions and release OK')
from pathlib import Path
cfg=Path('/var/lib/dds-pad/tuning')
assert not cfg.read_bytes()
def configure(data):
 cfg.write_text(data+'\n')
 time.sleep(.75)
 s.SDL_PumpEvents()
def held(k):
 return s.SDL_GameControllerGetButton(p,k)
try:
 configure('25 0 100 200 6 1 0 0 8')
 for k,b in [(304,1),(305,0),(307,3),(308,2)]:
  check(1,k,1,lambda:held(b),1)
 print('face swap OK')
 check(3,0,3000,lambda:s.SDL_GameControllerGetAxis(p,0),0,40)
 check(3,1,10240,lambda:s.SDL_GameControllerGetAxis(p,1),-16384,40)
 check(3,3,4096,lambda:s.SDL_GameControllerGetAxis(p,2),-16384,40)
 print('radial deadzone, sensitivity and inversion OK')
 emit(1,304,1)
 assert held(1) and not held(0)
 configure('0 0 100 100 0 0 0 0 8')
 assert held(0) and not held(1)
 emit(1,304,0)
 assert not held(0) and not held(1)
 print('held button remap OK')
 configure('0 0 100 100 0 0 0 1 6')
 emit(1,304,1)
 now=time.monotonic()
 states=[]
 while time.monotonic()-now<1:
  s.SDL_PumpEvents()
  v=held(0)
  if not states or states[-1]!=v:states.append(v)
  time.sleep(.005)
 emit(1,304,0)
 assert 10<=len(states)<=15,states
 for i in range(30):
  time.sleep(.01)
  s.SDL_PumpEvents()
  assert not held(0)
 print('turbo edges',len(states)-1,'release OK')
finally:
 emit(1,304,0)
 cfg.write_bytes(b'')
 time.sleep(.65)
s.SDL_GameControllerClose(p)
s.SDL_Quit()
