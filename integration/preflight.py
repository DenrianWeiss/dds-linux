#!/usr/bin/env python3
"""Read-only preflight for the matching RG DDS Android 14 B-slot release."""
from pathlib import Path
import hashlib,re,subprocess,sys

def require(ok,message):
    if not ok: raise SystemExit(message)
def check(serial,run,root):
    def var(key):
        output=run(['fastboot','-s',serial,'getvar',key])
        value=re.search(r'(?m)^\s*(?:\(bootloader\)\s*)?'+re.escape(key)+r':\s*([^\s]+)',output)
        require(value,'Cannot read '+key)
        return value[1]
    for key,want in [('serialno',serial),('product','pineapple'),('is-userspace','yes'),('unlocked','yes'),('current-slot','b'),('slot-unbootable:b','no')]:
        require(var(key)==want,'STOP: '+key+' mismatch')
    sums={n:h for h,n in (line.split(maxsplit=1) for line in (root/'SHA256SUMS').read_text().splitlines())}
    for name,size in [('boot',96<<20),('init_boot',8<<20)]:
        fn=name+'_b.img'
        p=root/fn
        require(int(var('partition-size:'+name+'_b'),0)==size==p.stat().st_size,'STOP: size mismatch '+fn)
        with p.open('rb') as f:
            require(f.read(8)==b'ANDROID!','STOP: Android header '+fn)
            f.seek(0)
            require(hashlib.file_digest(f,'sha256').hexdigest()==sums.get(fn),'STOP: SHA256 '+fn)
    print('PASS: fastbootd, unlocked B slot, product, sizes and file hashes. No writes performed.')
if __name__=='__main__':
    require(len(sys.argv)==2 and bool(re.fullmatch('[a-zA-Z0-9._-]+',sys.argv[1])),'Usage: python3 preflight.py SERIAL')
    def run(args):
        return subprocess.check_output(args,stderr=subprocess.STDOUT,timeout=10,text=True)
    check(sys.argv[1],run,Path(__file__).resolve().parent)
