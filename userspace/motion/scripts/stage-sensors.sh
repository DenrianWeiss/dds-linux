#!/bin/bash
# Use only a copy of this board's factory sensor registry.
set -eu
cd /dds
python3 scripts/android-audio.py --sensors
umask 077
p=$(mktemp)
trap 'unlink "$p"' EXIT
python3 scripts/persist-copy.py "$p"
r=/android/sensors
d=$(mktemp -d)
debugfs -R "rdump /sensors $d" "$p"
cp -a "$d/sensors/." "$r/mnt/vendor/persist/sensors/"
python3 -c "import shutil,sys;shutil.rmtree(sys.argv[1])" "$d"
test -f "$r/mnt/vendor/persist/sensors/registry/registry/sensors_registry"
chown -R root:root "$r/mnt/vendor/persist/sensors"
chmod -R u+rwX "$r/mnt/vendor/persist/sensors"
chmod 755 "$r/mnt/vendor/persist/sensors"
du -sh "$r/mnt/vendor/persist/sensors"
python3 scripts/filter-dds-sensors.py "$r"
tar -C "$r" -czf /dds/work/sensors.tar.gz .
