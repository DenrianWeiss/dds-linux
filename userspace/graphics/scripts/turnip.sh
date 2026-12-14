#!/bin/bash
# Run in the ARM64 builder. Use the signed Debian source index and TUNA mirror.
set -euo pipefail
mkdir -p /mesa
cd /mesa
echo 'deb-src http://mirrors.tuna.tsinghua.edu.cn/debian trixie main' >/etc/apt/sources.list.d/dds-mesa.list
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends dpkg-dev meson ninja-build python3-mako python3-yaml python3-packaging python3-ply python3-pycparser libexpat1-dev libzstd-dev zlib1g-dev libxcb-dri3-dev libxcb-present-dev libxcb-sync-dev libxcb-xfixes0-dev libxcb-randr0-dev libxcb-shm0-dev libxshmfence-dev libx11-xcb-dev libvulkan-dev libwayland-dev wayland-protocols glslang-tools libxrandr-dev libxxhash-dev g++ libdrm-dev libudev-dev libxext-dev libxfixes-dev libxcb-glx0-dev libxcb-keysyms1-dev libxcb-dri2-0-dev libxcb-xinput-dev libxkbcommon-dev libdisplay-info-dev pkg-config libarchive-dev vulkan-tools
if ! test -d mesa-25.0.7; then apt-get source mesa=25.0.7-2+deb13u1; fi
cd mesa-25.0.7
# Avoid readback from write-combined KGSL memory on the X11 copy path.
if patch --dry-run --batch --forward -p1 </dds/desktop/turnip-kgsl-wsi.patch >/dev/null; then
    patch --batch --forward -p1 </dds/desktop/turnip-kgsl-wsi.patch
else
    patch --dry-run --batch -R -p1 </dds/desktop/turnip-kgsl-wsi.patch
fi
meson setup --wrap-mode=nofallback /mesa/turnip -Dbuildtype=release -Dplatforms=x11 -Dvulkan-drivers=freedreno -Dfreedreno-kmds=kgsl -Dgallium-drivers= -Dllvm=disabled -Dglx=disabled -Dopengl=false -Degl=disabled -Dgles1=disabled -Dgles2=disabled -Dvideo-codecs= -Dshared-glapi=disabled -Dvalgrind=disabled -Dlibunwind=disabled
ninja -C /mesa/turnip -j5 src/freedreno/vulkan/libvulkan_freedreno.so
strip -o /dds/work/libvulkan_freedreno.so /mesa/turnip/src/freedreno/vulkan/libvulkan_freedreno.so
cp /usr/bin/vulkaninfo /dds/work/
