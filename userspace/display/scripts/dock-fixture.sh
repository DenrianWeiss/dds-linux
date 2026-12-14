#!/bin/bash
# Run inside the ARM64 image builder. Format only the newly created regular file.
set -euo pipefail
cd /dds
test -x /rootfs/usr/sbin/mkntfs
f=$(mktemp /rootfs/tmp/dds-usb-XXXXXX)
trap 'unlink "$f"' EXIT
truncate -s 64M "$f"
chroot /rootfs mkntfs -F -Q -L DDSTEST "${f#/rootfs}"
cp "$f" work/otg-test.raw
