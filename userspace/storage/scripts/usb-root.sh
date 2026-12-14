#!/bin/bash
set -euo pipefail
cd /dds
test -x "${DDS_IMAGE_ROOT:-/rootfs}"/usr/lib/systemd/systemd
img=$(mktemp)
trap 'rm -f "$img"' EXIT
mkfs.ext4 -F -q -L DDS_ROOT -m 1 -d "${DDS_IMAGE_ROOT:-/rootfs}" "$img" 3840M
e2fsck -fn "$img"
zstd -T4 -9 -f "$img" -o out/dds-root.ext4.zst
