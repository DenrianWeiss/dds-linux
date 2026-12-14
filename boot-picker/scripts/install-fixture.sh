#!/bin/bash
# Inside the ARM64 build container, create a test-only SD and simulate local approval.
set -euo pipefail
cd /dds
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
sed 's/if(!menu_progress(7,received,total)||!confirm_install())return -1;/\/\* VM approval only *\//' loader/receive.c >"$d/approve.c"
gcc -Os -s -static -I/usr/include/libdrm loader/control.c "$d/approve.c" loader/menu.c -ldrm -lzstd -o work/approve
truncate -s 8192M "$d/sd"
sgdisk -n 1:2048:16775167 -t 1:0700 "$d/sd"
truncate -s 8190M "$d/part"
mkfs.exfat "$d/part"
dd if="$d/part" of="$d/sd" bs=1M seek=1 conv=sparse,notrunc status=none
cp --sparse=always "$d/sd" work/install-test.raw
mkdir -p "$d/root"/{etc,usr/lib/systemd,sbin,bin,dev,proc,sys,media/dds-card}
touch "$d/root/etc/dds-release"
cp work/busybox "$d/root/bin/sh"
printf '#!/bin/sh\necho MINI_BOOT_OK\nwhile :;do sleep 1;done\n' >"$d/root/usr/lib/systemd/systemd"
chmod +x "$d/root/usr/lib/systemd/systemd"
ln -s ../usr/lib/systemd/systemd "$d/root/sbin/init"
mkfs.ext4 -q -F -L DDS_ROOT -d "$d/root" "$d/mini" 32M
zstd -q -f "$d/mini" -o work/minimal.zst
