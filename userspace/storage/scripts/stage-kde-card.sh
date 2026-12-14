#!/bin/bash
# Only stage a new image beside the running system. Never resize a partition.
set -euo pipefail
card=/media/dds-card
src=/run/dds-inbox/dds-root.ext4.zst
dst=$card/dds-kde.ext4
[[ $(findmnt -nro FSTYPE -M "$card") == exfat && ! -e $dst ]]
dev=$(findmnt -nro SOURCE -M "$card")
[[ $dev =~ ^/dev/(mmcblk[0-9]+)p[0-9]+$ && $(cat "/sys/block/${BASH_REMATCH[1]}/device/type") == SD ]]
[[ $(cat /sys/block/loop0/loop/backing_file) == "$card/dds-root.ext4" ]]
[[ $1 =~ ^[a-f0-9]{64}$ && $(sha256sum "$src"|cut -d' ' -f1) == "$1" ]]
(( $(df -B1 --output=avail "$card"|tail -1) > 18*1024*1024*1024 ))
tmp=$(mktemp "$card/dds-kde-stage.XXXXXXXX")
echo "Staging $tmp"
zstd -dc "$src" >"$tmp"
[[ $(blkid -p -o value -s LABEL "$tmp") == DDS_ROOT ]]
e2fsck -fn "$tmp"
truncate -s 16G "$tmp"
resize2fs "$tmp"
e2fsck -fn "$tmp"
sync -f "$tmp"
echo "$tmp" >/run/dds-inbox/kde-path
echo DDS_STAGED
