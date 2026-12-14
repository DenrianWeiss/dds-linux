"""Extract device test results separately from the QEMU report."""
from pathlib import Path
import re
lines=['RG DDS | 实机验证记录 | 2026-12-13',
'本次由 USB 启动，随后在内存中应用 PWM、Xorg、触控、ADSP、WPSS 修复。下列结果对应这一会话。',
'USB 传输时的镜像哈希与整合修复后的发行包哈希不同。','']
def collect(log,*patterns):
 text=Path('work',log+'.log').read_text(errors='replace')
 for pattern in patterns:
  m=re.search(pattern,text,re.M)
  assert m,(log,pattern)
  lines.append(m[0].strip())
collect('usb-v3c','^Ready for DDS USB boot:.*','^DDS accepted usb.*','^100% sent','^Verified and decompressed in RAM.*')
collect('usb-real-ev','^.*enumerated .*Debian-DDS.*')
collect('real-console','^/dev/loop0 ext4','^6.1.162-android14.*','^N: Name="retrogame_joypad"','^N: Name="virtual_gamepad"')
collect('rotate','^Xorg$','^xfce4-session$','^fcitx5$')
collect('touch2','^input/ts-sec -> DSI-2','^fts_ts_7411 -> DSI-1','^DSI-1 connected.*','^DSI-2 connected.*')
collect('ime-real','^pinyin$','^INPUT=你好$')
collect('onboard2','^.*"Onboard".*960x403.*120[+]1037.*')
collect('adsp2','^.*remote processor 3000000.remoteproc-adsp is now up.*','^98\nCharging')
collect('wpss','^.*remote processor 9bb00000.remoteproc-wpss is now up.*','^.*WLAN FW Initialization done.*')
collect('wifi2','^wlan0:wifi:disconnected','^73$')
lines.append('上行数字为扫描返回行数。未测试联网。')
collect('audio1','^--- no soundcards ---')
collect('bt2','^.*QCA Version size mismatch len 15.*')
lines.append('蓝牙测试结束后已关闭测试服务。')
collect('real-final','^0 loaded units listed.','^onboard$')
lines.append('触控方向修复后 XInput 矩阵读回（依次为上屏、下屏）')
matrices=re.findall(r'Coordinate Transformation Matrix .*',Path('work/touch-installed.log').read_text())
assert len(matrices)==2
lines.extend(matrices)
lines.append('用户实机复测确认两屏触控均正常。')
a,b=[re.findall('^([0-9a-f]{64})  /?(.*)$',Path('work',n+'.log').read_text(),re.M) for n in ['finalsha','rootsha']]
assert len(a)==6 and a==b
lines.append('镜像构建目录与实机显示配置 SHA-256 一致')
lines.extend(h+'  '+n for h,n in a)
Path('out/hardware.txt').write_text('\n'.join(lines)+'\n')
