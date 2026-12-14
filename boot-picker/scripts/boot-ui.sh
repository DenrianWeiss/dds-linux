#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
python3 loader/art.py
options=(-Wall -Wextra -Werror -Os -s -static -I/usr/include/libdrm)
gcc "${options[@]}" loader/control.c loader/receive.c loader/menu.c -ldrm -lzstd -o work/control
sed 's@"/dds/menu%d.zst"@"work/menu%d.zst"@' loader/menu.c >work/menu-test.c
gcc "${options[@]}" -DTEST_MENU work/menu-test.c -ldrm -lzstd -o work/menu-test
work/menu-test
gcc -Wall -Wextra -Os -s -static scripts/testkeys.c -o work/testkeys
