#!/bin/bash
# QEMU-only. Never install this module into the handheld rootfs.
set -eu
cd /dds
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cp /src/drivers/power/supply/test_power.c "$dir/"
echo 'obj-m := test_power.o' >"$dir/Makefile"
make -s -C /src O=/release ARCH=arm64 LLVM=-19 M="$dir" modules
llvm-strip-19 --strip-debug "$dir/test_power.ko" -o work/test_power.ko
