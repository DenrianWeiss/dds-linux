#!/bin/bash
set -euo pipefail
cd /dds
bash scripts/stage-sensors.sh
d=$(mktemp -d)
trap 'python3 -c "import shutil,sys;shutil.rmtree(sys.argv[1])" "$d"' EXIT
cp -a /rootfs "$d/root"
r="$d/root"
mkdir -p "$r/opt/dds-sensors"
cp -a /android/sensors/. "$r/opt/dds-sensors/"
install -m644 desktop/dds-sensors.service "$r/etc/systemd/system/"
grep -q 'dds-sensors.service' "$r/usr/local/sbin/dds-hardware"
mkfs.ext4 -F -q -L DDS_ROOT -m 1 -d "$r" "$d/root.ext4" 3072M
e2fsck -fn "$d/root.ext4"
zstd -T4 -3 -f "$d/root.ext4" -o work/sensor-test.ext4.zst
