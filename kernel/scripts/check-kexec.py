#!/usr/bin/python3
"""Check the arm64 DDS kexec_file_load path and unload immediately; no reboot."""
import ctypes as c
import fcntl
import hashlib
import os
from pathlib import Path
import signal
import stat
import struct
import sys
import time

def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def state():
    return int(Path('/sys/kernel/kexec_loaded').read_text())

def call(kernel,ramdisk,cmd,flags):
    # arm64 asm-generic/unistd.h and uapi/linux/kexec.h
    syscall=c.CDLL(None,use_errno=True).syscall
    syscall.restype=c.c_long
    if syscall(294,kernel,ramdisk,c.c_ulong(len(cmd)+1 if cmd else 0),
               c.c_char_p(cmd),c.c_ulong(flags)) != 0:
        code=c.get_errno()
        raise OSError(code,os.strerror(code))

def verify(f,expected):
    info=os.fstat(f.fileno())
    require(stat.S_ISREG(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022,'unsafe input')
    require(hashlib.file_digest(f,'sha256').hexdigest()==expected,'digest mismatch')
    f.seek(0)

def main():
    require(len(sys.argv)==3,'usage: sudo python3 check-kexec.py IMAGE_SHA256 INITRAMFS_SHA256')
    require(sys.platform=='linux' and os.uname().machine=='aarch64' and os.geteuid()==0,'requires root on arm64')
    require(Path('/sys/devices/soc0/machine').read_text().strip()=='SG_CLIFFS7P','unexpected machine')
    require(int(Path('/proc/sys/kernel/kexec_load_disabled').read_text())==0,'kexec disabled')
    require(state()==0,'another kexec image already loaded')
    require(Path('/sys/kernel/kexec_crash_loaded').read_text().strip()=='0','crash image already loaded')
    cmd=Path('/proc/cmdline').read_bytes().rstrip(b'\n')
    require(b'dds.stage=' not in cmd and b'--' not in cmd.split() and b'\x00' not in cmd,'unexpected command line')
    # This kernel prepends its compiled command line again on the second boot.
    args=Path('/proc/device-tree/chosen/bootargs').read_bytes().rstrip(b'\0')
    require(args and cmd.endswith(args),'unexpected DT bootargs')
    prefix=len(cmd)-len(args)
    cmd+=b' dds.stage=2'
    require(prefix+len(cmd)+1<=2048,'command line too long')
    print('estimated second command line bytes',prefix+len(cmd))
    mem={x.split(':')[0]:int(x.split()[1]) for x in Path('/proc/meminfo').read_text().splitlines() if ':' in x}
    require(mem['MemTotal']>=3145728 and mem['MemAvailable']>524288,'low memory')
    with open('/run/dds-kexec-check.lock','a') as lock, open('/boot/Image','rb') as kernel, open('/boot/dds.cpio.gz','rb') as ramdisk:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        verify(kernel,sys.argv[1])
        verify(ramdisk,sys.argv[2])
        head=kernel.read(64)
        require(head[56:60]==b'ARMd' and struct.unpack_from('<Q',head,16)[0]>0,'invalid Image')
        kernel.seek(0)
        require(ramdisk.read(2)==b'\x1f\x8b','invalid initramfs')
        ramdisk.seek(0)
        mask=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGHUP,signal.SIGTERM,signal.SIGINT,signal.SIGQUIT})
        try:
            require(state()==0,'kexec slot occupied')
            start=time.monotonic()
            call(kernel.fileno(),ramdisk.fileno(),cmd,0)
            try:
                loaded=state()
            finally:
                call(-1,-1,None,1) # KEXEC_FILE_UNLOAD
            final=state()
            print('DDS kexec_loaded',0,loaded,final,'elapsed_ms',round(1000*(time.monotonic()-start)))
            require((loaded,final)==(1,0),'unexpected kexec state')
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK,mask)

if __name__=='__main__':
    main()
