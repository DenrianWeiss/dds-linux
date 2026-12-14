"""Extract the reproducible test evidence, without terminal escape codes or passwords."""
from pathlib import Path
import re,hashlib
report=[]
def verify(log,required):
 text=re.sub(r'\x1b\[[0-9;]*m','',Path('work',log+'.log').read_text(errors='replace'))
 report.append('\n'+log)
 for expr in required:
  m=re.search(expr,text,re.M)
  assert m,(log,expr)
  report.append(m[0].strip())
 assert 'Kernel panic' not in text
checks=['DDS: switching to /dev/vda1','Reached target graphical.target','^0 loaded units listed','^Xorg$','^plasmashell$','^fcitx5$','^kwin_x11$','^DUMMY0 connected primary 1200x720[+]0[+]0','^DUMMY1 connected 960x720[+]120[+]720','^CONFIG_KEXEC_FILE=y']
verify('verified-l',['DDS: selection 1']+checks)
verify('verified-k',['DDS: selection 3','kexec_core: Starting new kernel','DDS: selection 1']+checks)
verify('capture-release',['DDS_CAPTURE_OK '+size+' '+codec for codec in ('png','h264') for size in ('1200 720','960 720','1200 1440')]+['DDS_CAPTURE_GUARD_OK','DDS_CAPTURE_TIMER_OK'])
verify('keyboard-release',['DDS_GEAR_OK','IME pinyin','DDS_PAGE_OK','typed dds你好','DDS_GESTURES_OK','DDS_META_DISPATCH_OK','DDS_PEN_INSERT_OK','DDS_STICKS_OK','DDS_KEYBOARD_OK','DDS_FRAME_OK'])
verify('hud-release',['DDS_GAMEPAD_UI_OK','DDS_NIGHT_UI_ROLLBACK_OK','DDS_FAN_EDITOR_OK','DDS_PASS_THROUGH 0','DDS_PASS_THROUGH 1','DDS_MONITOR_OK'])
verify('mt-release',['DDS_STICK_DRAG_OK 200','DDS_STICK_DRAG_OK 750','DDS_MT_OK 200','DDS_MT_OK 750','DDS_MT_DISCONNECT_OK','DDS_MT_INVALID_OK'])
verify('map-release',['DDS_MAP_LOGIC_OK','DDS_MAP_SCREENS_OK','DDS_MAP_XTEST_OK','MAP-42-DONE'])
verify('point-release',['DDS_STICK_PROFILE_OK','DDS_POINT_EDITOR_OK','DDS_POINT_OVERLAY_OK','DDS_POINT_FOCUS_OK','button-press 150 299','button-press 100 224','DDS_POINT_CROSS_SCREEN_OK','MAP-42-DONE'])
verify('verified-ime',['^DDS-IME$','^pinyin$','^INPUT=你好$'])
verify('usbtest',['ttyACM0: USB ACM device','HOST ACK: DDS OK linux','USB gadget removed','DDS: switching to /dev/mmcblk0p1','^rg-dds login:'])
verify('keytest',[f'DDS tile {i} confirmed' for i in range(6)]+['DDS: USB tile armed','DDS key test 1 passed','DDS key test 2 passed','both volume keys, waiting 90s'])
verify('uploadtest',['DDS OK usb','DDS READY','DDS VERIFIED rootfs','DDS: switching to /dev/loop0','^rg-dds login:'])
if Path('work/mini-install.log').exists():
 verify('mini-install',['DDS OK usb-sd','DDS CONFIRM SD','DDS SD OK','DDS: persistent /dev/mmcblk0p1/dds-kde.ext4','MINI_BOOT_OK'])
if Path('work/virt-install.log').exists():
 verify('virt-install',['DDS OK usb-sd','DDS CONFIRM SD','DDS SD OK','DDS: persistent /dev/vdb1/dds-kde.ext4','^rg-dds login:'])
for n in (1,2):
 verify('exfat/boot'+str(n),['DDS: persistent /dev/vda/dds-kde.ext4','^/dev/loop[0-9]+','^TEST-42-OK','DDS: exitrd '+('reboot' if n==1 else 'poweroff'),'DDS: inner root unmounted','DDS: outer exFAT unmounted'])
for case,code,marker in [
 ('clean',0,'SD exFAT and DDS_ROOT ext4 read-only checks passed'),
 ('dirty',6,'exFAT dirty flag remains set'),
 ('media',4,'Media failure flag set'),
 ('inner',5,'DDS_ROOT ext4 identity could not be verified'),
 ('journal',5,'DDS_ROOT may require journal replay')]:
 verify('exfat/card-check-'+case,['exFAT flags=0x[0-9a-f]+ dirty=[01] media_failure=[01]',marker,f'^DDS_CHECK_RC={code}', '^DDS_ZERO_WRITES'])
fallback=Path('work/no-sd-final.log').read_text(errors='replace')
report.append('\nno-sd-final | Android handoff only, full Android boot NOT verified')
for marker in ('DDS: selection 1','DDS: no valid SD root','DDS: Android','init: init first stage started!'):
 assert marker in fallback,marker
 _,fallback=fallback.split(marker,1)
 report.append(marker)
if 'Kernel panic' in fallback:
 report.append(next(line for line in fallback.splitlines() if 'Kernel panic' in line))
assert not Path('work/depmod.log').read_bytes()
report.insert(0,'RG DDS QEMU tests | virtual tests only, see flash-kde.txt for hardware results\nSHA256SUMS file digest '+hashlib.sha256(Path('out/SHA256SUMS').read_bytes()).hexdigest())
Path('out/validation.txt').write_text('\n'.join(report)+'\n')
