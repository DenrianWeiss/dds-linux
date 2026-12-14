#!/bin/sh
# No boot changes, suspend or module removal. Only --trial loads the vendor governor.
set -eu
cd /sys/devices/system/cpu
gov=cpuidle/current_governor
disabled=qcom_lpm/parameters/sleep_disabled
fail() { echo "$*" >&2; exit 1; }
mode=${1:---check}
case "$mode" in
    --check|--trial|--vm-test) ;;
    *) fail 'usage: sh dds-lpm-trial.sh [--check|--trial]' ;;
esac
test "$(id -u)" = 0 || fail 'requires root'
test "$(cat online)" = 0-7 || fail 'expected eight online CPUs'
test "$(cat cpuidle/current_driver)" = psci_idle || fail 'PSCI idle unavailable'
test "$(cat "$gov")" = menu || fail 'not starting from menu'
test ! -e /sys/module/qcom_lpm || fail 'driver already registered'
if test "$mode" = --vm-test; then
    grep -aq linux,dummy-virt /proc/device-tree/compatible || fail 'requires QEMU virt'
    insmod /lib/modules/qcom-cpufreq-hw.ko
    insmod /lib/modules/sched-walt.ko
    module=/lib/modules/qcom_lpm.ko
    delay=1
else
    test "$(cat /sys/devices/soc0/machine)" = SG_CLIFFS7P || fail 'unexpected board'
    grep -q 'Cqcom,lpm-cluster-dev' /sys/bus/platform/devices/soc:cluster-device/modalias || fail 'no LPM cluster'
    for c in 0 3 7; do
        test "$(cat cpufreq/policy$c/scaling_governor)" = walt || fail 'WALT is required'
    done
    grep -q '\[none\]' /sys/power/pm_test || fail 'PM test active'
    module=$(modinfo -n qcom_lpm)
    delay=10
fi
test "$(cat /sys/module/sched_walt/initstate)" = live || fail 'WALT module not ready'
echo "aa59fd820a16da4253ee1fb6d19e1158879f34549bf9bd8f711e7450404dbfa8  $module" | sha256sum -c -
counts() {
    for f in cpu[0-7]/cpuidle/state[1-9]/usage; do
        test -r "$f" || fail 'no idle counters'
        echo "$f $(cat "$f") $(cat "${f%usage}rejected") $(cat "${f%usage}time")"
    done
}
echo 'PSCI menu + WALT, idle counters (entries rejected microseconds)'
counts
test "$mode" != --check || exit 0
restore() {
    trap - EXIT INT HUP TERM
    if test -d /sys/module/qcom_lpm; then
        echo menu >"$gov"
        if test "${changed:-0}" = 1; then
            echo Y >"$disabled"
            test "$(cat "$disabled")" = 1 || fail 'failed to restore sleep setting'
        fi
        test "$(cat "$gov")" = menu || fail 'failed to restore governor'
        echo 'restored menu; module remains loaded'
    fi
}
trap restore EXIT
trap 'exit 2' INT HUP TERM
sync
insmod "$module"
test "$(cat "$gov")" = qcom-cpu-lpm || fail 'governor not selected'
test "$(cat "$disabled")" = 1 || fail 'unexpected sleep setting'
changed=1
echo N >"$disabled"
test "$(cat "$disabled")" = 0 || fail 'setting rejected'
echo 'qcom-cpu-lpm sleep_disabled=0 begin'
counts
sleep "$delay"
echo 'qcom-cpu-lpm end'
counts
