#!/bin/bash
set -eu
cd /dds
ccflags=(-Os -s -Wall -Werror -I/usr/include/libdrm)
gcc "${ccflags[@]}" scripts/test-pcc.c -ldrm -ldl -o work/test-pcc
work/test-pcc
gcc "${ccflags[@]}" scripts/test-pcc-io.c -ldrm -ldl -o work/test-pcc-io
work/test-pcc-io
gcc "${ccflags[@]}" -fPIC -shared desktop/dds-drm.c -ldrm -ldl -o work/dds-drm.so
gcc "${ccflags[@]}" desktop/dds-night.c -ldrm -lX11 -lXrandr -o work/dds-night
