import runpy,subprocess,os,sys,pty,time,select,tempfile,hashlib,struct,zlib
from pathlib import Path
from pack import unpack,run,modules
layout=runpy.run_path('desktop/dds-layout')
for modes in [{'DSI-1':(1200,720),'DSI-2':(960,720)},{'DSI-2':(720,960),'DSI-1':(720,1200)}]:
 plan=layout['plan'](modes,{})
 assert plan['top'][2:]==(1200,720,0,0)
 assert plan['bottom'][2:]==(960,720,120,720)
 for side,box in plan.items():
  a,b,c,d,e,f,*_=layout['matrix'](box,1200,1440)
  assert abs(a*.5+b*.5+c-.5)<1e-6
  assert abs(d*.5+e*.5+f-(.25 if side=='top' else .75))<1e-6
# Centre points are invariant under 180-degree errors. Exercise every
# physical corner, including the lower display's horizontal inset.
corners=[(0,0),(1,0),(1,1),(0,1)]
for rotation,order in [('normal',[0,1,2,3]),('right',[3,0,1,2]),
                       ('left',[1,2,3,0]),('inverted',[2,3,0,1])]:
 for w,x,y in [(1200,0,0),(960,120,720)]:
  box=('DSI',rotation,w,720,x,y)
  a,b,c,d,e,f,*_=layout['matrix'](box,1200,1440)
  for (u,v),idx in zip(corners,order):
   px,py=corners[idx]
   assert abs((a*u+b*v+c)*1200-(x+w*px))<1e-6
   assert abs((d*u+e*v+f)*1440-(y+720*py))<1e-6
print('dual-panel geometry, centres and 32 corner mappings OK')
fixture=Path('out/dds-root.ext4.zst').open('rb').read(8192)
tmp=tempfile.NamedTemporaryFile()
tmp.write(fixture)
tmp.flush()
choose=runpy.run_path('desktop/dds-fan')['choose']
assert [choose(t,85) for t in (44000,52500,64000,72000,80000,None)]==[85,128,165,205,252,252]
assert choose(50000,128)==128 and choose(47000,128)==85
fan=choose.__globals__
v=fan['baseline']
resolve=fan['resolve']
assert fan['request'](42500,(3,*v[1:]))==134
for m in range(5):
 for temp in range(0,110001,100):
  for old in (0,85,128,165,205,252):
   args=(m,*v[1:])
   result=resolve(temp,old,args)
   assert choose(temp,old)<=result<=252
   if m==0: assert result==choose(temp,old)
   assert resolve(temp,old,args,3)==252
 assert resolve(None,0,(m,*v[1:]))==252
print('thermal thresholds, profiles, sensor loss and hysteresis OK')
for target in ['linux','android','kexec','usb']:
 master,slave=pty.openpty()
 ttyname=os.ttyname(slave)
 proc=subprocess.Popen([sys.executable,'scripts/dds-usb.py',target,'--port',ttyname,'--timeout','4','--rootfs',tmp.name])
 time.sleep(.3)
 os.write(master,b'DDS  [a] Android  [l] Linux  [k] kexec Linux'+(b' [clock]' if target=='usb' else b'')+b'\r\n')
 assert select.select([master],[],[],5)[0]
 request=os.read(master,20)
 if target=='usb':
  assert request.startswith(b'\ru ') and abs(int(request[3:-1])-time.time())<5
 else: assert request==b'\r'+target[:1].encode()+b'\r'
 os.write(master,b'DDS OK '+target.encode()+b'\r\n')
 if target=='usb':
  def receive(n):
   data=b''
   while len(data)<n:
    assert select.select([master],[],[],4)[0]
    data+=os.read(master,n-len(data))
   return data
  header=f'DDS1 {len(fixture)} {hashlib.sha256(fixture).hexdigest()}\n'.encode()
  assert receive(len(header))==header
  os.write(master,b'DDS READY\r\n')
  assert receive(len(fixture))==fixture
  os.write(master,b'DDS VERIFIED rootfs\r\n')
 assert proc.wait(timeout=5)==0
 os.close(master);os.close(slave)
master,slave=pty.openpty()
proc=subprocess.Popen([sys.executable,'scripts/dds-usb.py','usb-sd','--port',os.ttyname(slave),'--rootfs','-'],stdin=subprocess.PIPE)
time.sleep(.4)
os.write(master,b'DDS  [a] Android  [l] Linux  [k] kexec Linux [clock]\r\n')
assert receive(3)==b'\rs '
assert len(receive(11))==11
os.write(master,b'DDS OK usb-sd\r\n')
assert receive(5)==b'DDS2\n'
os.write(master,b'DDS READY\r\n')
proc.stdin.write(fixture)
proc.stdin.close()
assert receive(4)==len(fixture).to_bytes(4,'big')
assert receive(len(fixture))==fixture
assert receive(68)==bytes(4)+hashlib.sha256(fixture).hexdigest().encode()
os.write(master,b'DDS CONFIRM SD\r\nDDS WRITING SD\r\nDDS SD OK\r\n')
assert proc.wait(timeout=5)==0
os.close(master);os.close(slave)
print('host serial commands OK')
def ram(p):
 b=Path(p).read_bytes()
 return {n:d for n,h,d in unpack(run('lz4','-dc',data=b[4096:4096+struct.unpack_from('<I',b,12)[0]]))}
original=ram('RG-DDS-firmware-20261212/boot-images/init_boot_b.img')
new=ram('out/init_boot.img')
assert original.pop('init')==new['init.android']
assert all(new[k]==v for k,v in original.items())
assert new['init']==Path('loader/init').read_bytes()
assert all(Path('work/vendor'+m).exists() for m in modules().decode().splitlines())
b=Path('out/boot.img').read_bytes()
assert b[4096:4096+struct.unpack_from('<I',b,8)[0]]==Path('out/Image').read_bytes()
print('boot payload, vendor dependencies and original Android init OK')
with open('out/dds-sd.img','rb') as f:
 f.seek(512)
 header=f.read(512)
 assert header[:8]==b'EFI PART'
 f.seek(1024)
 start=struct.unpack_from('<Q',f.read(128),32)[0]
 f.seek(start*512+1024)
 sb=f.read(256)
 assert sb[56:58]==b'\x53\xef' and sb[120:129]==b'DDS_ROOT\0'
 print('GPT and DDS_ROOT OK')
assert new['dds/modules']==modules()
for ko in ('pinctrl-cliffs','gcc-cliffs','qnoc-cliffs','sdhci-msm','dwc3-msm'):
 assert ('/lib/modules/'+ko+'.ko\n').encode() in new['dds/modules']
wlan=runpy.run_path('desktop/dds-wlan')
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 for idx,(compat,driver) in enumerate(wlan['MODULES'].items()):
  node=root/str(idx)
  node.mkdir()
  (node/'compatible').write_bytes(compat.encode()+b'\0generic\0')
  assert wlan['resolve']([node])==driver
  (node/'status').write_bytes(b'disabled\0')
  assert wlan['resolve']([node]) is None
  (node/'status').write_bytes(b'okay\0')
 try: wlan['resolve'](root.iterdir())
 except ValueError: pass
 else: raise AssertionError('ambiguous WLAN was not rejected')
 assert wlan['resolve'](root.iterdir(),'off') is None
print('Cliffs loader and WLAN selection OK')
