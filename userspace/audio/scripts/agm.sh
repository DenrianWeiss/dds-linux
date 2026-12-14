#!/bin/bash
set -eu
python3 scripts/android-audio.py --agm
r=/android/agm
cp /android/system/lib64/libc++.so "$r/system/lib64/"
clang-19 --target=aarch64-linux-android34 -fuse-ld=lld-19 -fPIC -shared -nostdlib -o "$r/vendor/lib64/agm-init.so" desktop/agm-init.c -L"$r/vendor/lib64" -lagm -L"$r/system/lib64" -lc
install -m644 desktop/dds-backend.xml "$r/vendor/etc/backend_conf.xml"
