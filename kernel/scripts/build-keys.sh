#!/bin/bash
set -eu
cd /dds
mkdir -p /tmp/dds-keys
cp kernel/dds-keys/{Makefile,dds_f11.c} /tmp/dds-keys/
make -s -C /src O=/release ARCH=arm64 LLVM=-19 M=/tmp/dds-keys modules
llvm-strip-19 --strip-debug /tmp/dds-keys/dds_f11.ko -o work/dds_f11.ko
