#!/usr/bin/env python3
"""Read-only DDS board report. No root, mounts, state changes or partition access."""
from pathlib import Path
import subprocess,sys,json

def adb(*args):
    return subprocess.run(['adb',*args],capture_output=True,text=True,timeout=20,check=True).stdout.strip()

targets=[line.split()[0] for line in adb('devices').splitlines()[1:] if line.endswith('\tdevice')]
if len(targets)!=1:
    sys.exit('Connect exactly one authorized ADB device. No report was collected.')
def shell(command):
    return adb('-s',targets[0],'shell',command)
model=shell('getprop ro.product.vendor.model')
if model.lower().replace(' ','').replace('-','')!='rgdds':
    sys.exit('Connected device is not identified as RG DDS.')
report={'model':model}
for prop in ['ro.product.vendor.device','ro.board.platform','ro.soc.model','ro.vendor.build.fingerprint','ro.boot.slot_suffix','ro.boot.dtbo_idx','ro.boot.dtb_idx','ro.boot.flash.locked','ro.boot.verifiedbootstate','ro.boot.usbcontroller','ro.boot.vbmeta.digest']:
    report[prop]=shell('getprop '+prop)
for key,cmd in {
 'kernel':'uname -r',
 'device_tree':r"""for f in /proc/device-tree/model /proc/device-tree/compatible; do [ ! -r "$f" ] || tr '\000' '\n' < "$f"; done""",
 'soc':r"""for f in /sys/devices/soc0/{soc_id,machine,revision} /sys/devices/system/soc/soc0/{soc_id,machine,revision}; do if [ -r "$f" ]; then echo "$f"; cat "$f"; fi; done""",
 'modules':"""awk '{print $1}' /proc/modules | sort""",
 'screen_modes':"""for f in /sys/class/drm/card*-DSI-*/{modes,status} /sys/class/drm/card*-DSI-*/panel_name; do if [ -r "$f" ]; then echo "$f"; cat "$f"; fi; done""",
 'internal_touch':"""grep -E '^P: Phys=input/ts|^N: Name="(fts_ts|goodix|virtual_gamepad)' /proc/bus/input/devices""",
 'mmc':"""for f in /sys/block/mmcblk*/device/type; do if [ -r "$f" ]; then echo "$f"; cat "$f"; fi; done""",
 'usb_udc':'ls /sys/class/udc',
 'power':'ls /sys/class/power_supply',
 'audio':'cat /proc/asound/cards',
}.items():
    try: report[key]=shell(cmd)
    except subprocess.CalledProcessError: report[key]=None
path=Path('work/device.json')
path.parent.mkdir(exist_ok=True)
path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print(path)
