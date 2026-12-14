#!/bin/bash
set -euo pipefail
d=$(mktemp -d)
cd "$d"
truncate -s 4096M sd.img
id=$(cat /proc/sys/kernel/random/uuid)
sgdisk -n 1:2048:8386559 -c 1:DDS_ROOT -t 1:8300 -u 1:"$id" sd.img
echo "$id" >"${DDS_IMAGE_ROOT:-/rootfs}/var/lib/dds-setup/partuuid"
mkfs.ext4 -q -L DDS_ROOT -m 1 -F -d "${DDS_IMAGE_ROOT:-/rootfs}" root.img 4094M
e2fsck -fn root.img
dd if=root.img of=sd.img bs=1M seek=1 conv=sparse,notrunc status=none
sgdisk -v sd.img
zstd -T4 -2 -f sd.img -o /dds/"${1:-out/dds-sd.img.zst}"
rm -f root.img sd.img
rmdir "$d"
