#!/bin/bash
# Keep the reusable build root pristine. Apply the desktop account to a private copy.
set -euo pipefail
cd /dds
user=$(cat work/username)
[[ $user =~ ^[a-z][a-z0-9_-]{0,30}$ ]]
[[ -s work/password ]]
export DDS_IMAGE_ROOT=$(mktemp -d /tmp/dds-release.XXXXXXXX)
r=$DDS_IMAGE_ROOT
trap 'rm -rf -- "$DDS_IMAGE_ROOT"' EXIT
cp -a /rootfs/. "$r/"
bash scripts/dds-account.sh "$r" "$user"
printf '%s:%s\n' "$user" "$(cat work/password)" | chroot "$r" chpasswd
[[ $(chroot "$r" id -u "$user") = 1000 && $(stat -c %u "$r/home/$user") = 1000 ]]
chroot "$r" id "$user"
# Do not ship the previous account's shadow backup.
for f in shadow gshadow passwd group; do rm -f "$r/etc/$f-"; done
bash scripts/install-firstboot.sh "$r"
bash scripts/usb-root.sh
bash scripts/disk.sh
