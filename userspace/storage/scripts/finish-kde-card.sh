#!/bin/bash
set -euo pipefail
src=$(cat /run/dds-inbox/kde-path)
[[ $src =~ ^/media/dds-card/dds-kde-stage\.[a-zA-Z0-9]{8}$ && $(stat -c %s "$src") == 17179869184 ]]
dst=/media/dds-card/dds-kde.ext4
[[ ! -e $dst && $(findmnt -nro FSTYPE -M /media/dds-card) == exfat ]]
tmp=$(mktemp -d /run/inspect-root.XXXXXXXX)
trap 'if mountpoint -q "$tmp";then umount "$tmp";fi; rmdir "$tmp"' EXIT
mount -o loop,rw,nosuid,nodev,noexec "$src" "$tmp"
test -x "$tmp/usr/bin/startplasma-x11" || test -f "$tmp/usr/bin/startplasma-x11"
test ! -e "$tmp/usr/bin/xfce4-session"
test -f "$tmp/usr/local/bin/dds-keyboard"
cmp /boot/Image "$tmp/boot/Image"
[[ $(sha256sum /run/dds-inbox/dds.cpio.gz |cut -d' ' -f1) == "$1" ]]
install -m644 /run/dds-inbox/dds.cpio.gz "$tmp/boot/dds.cpio.gz"
# Private connection data stays on this same handheld, outside published images.
for folder in etc/NetworkManager/system-connections var/lib/bluetooth;do
 if [[ -d /$folder ]];then mkdir -p "$tmp/$folder"; cp -a "/$folder/." "$tmp/$folder/"; fi
done
test -f "$tmp/usr/lib/python3/dist-packages/cairo/__init__.py"
test -f "$tmp/usr/lib/python3/dist-packages/gi/__init__.py"
sync -f "$tmp" 
umount "$tmp"
e2fsck -fn "$src"
mv -nT "$src" "$dst"
test ! -e "$src"
sync -f "$dst"
echo DDS_KDE_READY
