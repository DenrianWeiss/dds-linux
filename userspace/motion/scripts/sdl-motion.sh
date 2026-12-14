#!/bin/bash
# Build a private SDL2 from the Debian sources for the opt-in motion launcher.
set -euo pipefail
cd /dds
base=https://mirrors.tuna.tsinghua.edu.cn/debian/pool/main/libs/libsdl2
mkdir -p /tmp/dds-motion-src
cd /tmp/dds-motion-src
while read -r hash file; do
    if ! echo "$hash  $file"|sha256sum -c --status; then
        curl -fLsS --retry 3 "$base/$file" -o "$file"
    fi
    echo "$hash  $file"|sha256sum -c
done <<'FILES'
5a503739b28a4ada274e7bba0f9147fe6dff9466e65a7180c0b5a6f0cb64f4fc libsdl2_2.32.4+dfsg-1.debian.tar.xz
b2259e51d2953963d4f81e4b9028d85ffa646d2ac2a657ae19cefc3589d961e7 libsdl2_2.32.4+dfsg-1.dsc
d364cded8bf41f3f503014d3fb6473f1a7077ff468da1638dae4a6bec6ef2277 libsdl2_2.32.4+dfsg.orig.tar.gz
FILES
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
dpkg-source --no-check -x libsdl2_2.32.4+dfsg-1.dsc "$d/src"
cd "$d/src"
patch -p1 </dds/desktop/sdl2-dds.patch
./configure --disable-static --disable-rpath --enable-libudev --enable-video-x11 --enable-pulseaudio --enable-video-opengl --enable-video-opengles2 --disable-video-opengles1 --enable-video-vulkan --enable-video-wayland --enable-fcitx --disable-joystick-mfi
make -j6
strip -o /dds/work/libSDL2-2.0.so.0 build/.libs/libSDL2-2.0.so.0
cp LICENSE.txt /dds/work/SDL2-LICENSE.txt
