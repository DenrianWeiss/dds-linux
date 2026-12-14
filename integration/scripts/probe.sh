#!/bin/bash
set -e
cd /src
export ARCH=arm64 LLVM=-19
mkdir -p /test
cp /dds/work/config /test/.config
touch /test/abi_symbollist.raw
for args in '-d WERROR -d TRIM_UNUSED_KSYMS' '-e KEXEC -e KEXEC_FILE -e DEVTMPFS -e VT -e VT_CONSOLE -e FHANDLE -e VIRTIO_BLK -e VIRTIO_MMIO -e AUTOFS_FS -e TMPFS_POSIX_ACL -e SECURITY_SELINUX_BOOTPARAM' '-d MODULE_SIG_PROTECT -d LOCALVERSION_AUTO' '-d DEBUG_INFO_DWARF4 -e DEBUG_INFO_NONE'; do
 scripts/config --file /test/.config $args
 make -s O=/test olddefconfig
 make -s O=/test -j4 kernel/module/version.o
 echo "$args"
 grep 'SYMVER module_layout' /test/kernel/module/.version.o.cmd
done
