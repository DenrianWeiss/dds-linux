#!/bin/bash
set -euo pipefail
mkdir -p /src /release
cd /src
if ! test -e Makefile; then tar xzf /dds/work/kernel.tar.gz --strip-components=1; fi
sh /dds/scripts/kexec-fix.sh
python3 /dds/scripts/qca-uart.py
python3 /dds/scripts/qca-nvm.py
python3 /dds/scripts/qca-timeout.py
cp /dds/work/config /release/.config
scripts/config --file /release/.config --disable LOCALVERSION_AUTO --set-str LOCALVERSION "-android14-11-maybe-dirty" --disable TRIM_UNUSED_KSYMS --disable MODULE_SIG_PROTECT --disable WERROR --enable KEXEC --enable KEXEC_FILE --enable DEVTMPFS --enable VT --enable VT_CONSOLE --enable UNIX98_PTYS --enable FHANDLE --enable VIRTIO_BLK --enable VIRTIO_MMIO --enable AUTOFS_FS --enable INOTIFY_USER --enable CONFIGFS_FS --enable TMPFS_POSIX_ACL --enable INPUT_UINPUT --enable INPUT_JOYDEV
export ARCH=arm64 LLVM=-19
make O=/release olddefconfig
cp /release/.config /dds/out/kernel.config
make O=/release -j$(nproc) Image modules
cp /release/arch/arm64/boot/Image /release/Module.symvers /dds/out/
