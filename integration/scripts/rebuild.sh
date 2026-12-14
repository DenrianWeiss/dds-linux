#!/bin/bash
# Run on the ARM64 Mac in the original firmware directory with Docker Desktop.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p out work/vendor
test -s work/username || echo dds >work/username
python3 scripts/input-assets.py
export DOCKER_DEFAULT_PLATFORM=linux/arm64
base=debian:trixie-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
kernel=98398ce3c343849bfd6345008bbf255490bff40f
if ! test -s work/kernel.tar.gz; then
 curl -fsSL "https://codeload.github.com/aosp-mirror/kernel_common/tar.gz/$kernel" -o work/kernel.tar.gz
fi
echo 'bc05049fe038b716a7ffb4c5098dc0b0315f626fc4ff6a8e9247d713c9745a17  work/kernel.tar.gz' | shasum -a 256 -c -
if ! test -s work/avbtool.py; then
 curl -fsSL 'https://android.googlesource.com/platform/external/avb/+/refs/heads/main/avbtool.py?format=TEXT' | base64 -D >work/avbtool.py
fi
(umask 077; test -s work/password || openssl rand -hex 10 >work/password)
python3 scripts/extract.py
python3 scripts/extract-android-runtime.py
python3 scripts/extract-audio-ext.py
(cd work/vendor; lz4 -dc ../ram0 | cpio -idmu)
b=$(docker run -d -v "$PWD:/dds" -w /dds "$base" sleep infinity)
d=$(docker run -d -v "$PWD:/dds" -w /dds "$base" sleep infinity)
echo "Build container $b, desktop container $d"
trap 'docker stop "$b" "$d" >/dev/null' EXIT
docker exec "$b" bash -ec '
 mv /etc/apt/sources.list.d/debian.sources /tmp/
 echo "deb http://mirrors.tuna.tsinghua.edu.cn/debian trixie main contrib non-free-firmware" >/etc/apt/sources.list
 apt-get update
 DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ca-certificates curl xz-utils zstd cpio lz4 e2fsprogs python3 python3-pil fonts-noto-cjk make gcc libc6-dev bc bison flex libelf-dev libssl-dev kmod rsync file clang-19 lld-19 llvm-19 libncurses-dev git dwarves busybox-static mtools gdisk dosfstools libzstd-dev libdrm-dev libxrandr-dev libx11-dev dpkg-dev patch pkg-config libsdl2-dev libudev-dev libdecor-0-dev
 mkdir -p /fw/bt /dsp /rootfs
 for i in vendor_dlkm_a system_dlkm_a vendor_a odm_a; do
   mkdir -p /extract/$i
   debugfs -R "rdump / /extract/$i" work/$i
 done
 mcopy -sn -i work/modem_a "::/image/*" /fw
 mcopy -sn -i work/bluetooth_a "::/image/*" /fw/bt
 debugfs -R "rdump / /dsp" work/dsp_a
 cp /bin/busybox work/
 bash scripts/boot-ui.sh
 bash scripts/stage-runtime.sh
 bash scripts/stage-vndk.sh
 bash scripts/agm.sh
 bash scripts/av-build.sh
 bash scripts/stage-sensors.sh
 bash scripts/stage-pad.sh
 bash scripts/sdl-motion.sh
 bash scripts/turnip.sh
 bash scripts/kernel.sh
 python3 scripts/abi.py out/Module.symvers >out/abi.txt
'
python3 scripts/pack.py
docker exec "$d" bash -ec 'bash scripts/desktop.sh && bash scripts/configure.sh'
docker export "$d" | docker exec -i "$b" tar -xf - -C /rootfs
docker exec "$b" bash -ec 'bash scripts/root.sh && bash scripts/userland.sh'
zstd -df out/dds-sd.img.zst -o out/dds-sd.img
python3 scripts/check.py
python3 scripts/source-archives.py
(cd out; shasum -a 256 Image dds.cpio.gz boot.img init_boot.img dds-sd.img dds-sd.img.zst dds-root.ext4.zst kernel.config Module.symvers packages.txt boot-menu-*.png >SHA256SUMS)
