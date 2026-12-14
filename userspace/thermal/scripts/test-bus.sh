#!/bin/bash
# Exercise the script against synthetic sysfs files without touching real limits.
set -euo pipefail
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
sed -e "s@/sys/devices/soc0/machine@$root/machine@" -e "s@/sys/devices/system/cpu/bus_dcvs@$root@" desktop/dds-bus >"$root/apply"
cd "$root"
echo SG_CLIFFS7P >machine
mkdir -p DDR/24091000.qcom,bwmon-ddr LLCC/240b7400.qcom,bwmon-llcc DDR/soc:qcom,memlat:ddr:{prime,prime-latfloor} L3/soc:qcom,memlat:l3:{gold,prime} DDRQOS/soc:qcom,memlat:ddrqos:{gold,prime,prime-latfloor}
for bus in DDR DDRQOS L3 LLCC; do
    echo 32 >"$bus/hw_min_freq"
    echo 99 >"$bus/boost_freq"
done
mv LLCC/240b7400.qcom,bwmon-llcc LLCC/absent
if bash apply; then exit 1; fi
test "$(cat DDR/boost_freq)" = 99
mv LLCC/absent LLCC/240b7400.qcom,bwmon-llcc
bash apply
for bus in DDR DDRQOS L3 LLCC; do test "$(cat "$bus/boost_freq")" = 32; done
test "$(cat DDR/soc:qcom,memlat:ddr:prime/freq_scale_pct)" = 25
echo 'Incomplete monitors leave boosts untouched. All four configured when present.'
