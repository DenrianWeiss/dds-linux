#!/bin/bash
set -euo pipefail
mkdir -p /tmp/dds-av
cd /tmp/dds-av
src=ffmpeg_7.1.6.orig.tar.xz
test -f "$src" || curl -fsSL "https://mirrors.tuna.tsinghua.edu.cn/debian-security/pool/updates/main/f/ffmpeg/$src" -o "$src"
echo "d1406dea139dba8b99409d78222272fe25fe30cc5dad7e11c70874f45e4ed17f  $src" | sha256sum -c -
test -d ffmpeg-7.1.6 || tar xf "$src"
cd ffmpeg-7.1.6
test -f config.h || ./configure --disable-static --enable-shared --disable-programs --disable-doc --disable-debug --disable-autodetect --enable-v4l2-m2m --disable-encoders --enable-encoder=rawvideo,wrapped_avframe,pcm_s16le,png,mjpeg --disable-muxers --disable-demuxers --disable-filters --disable-devices --disable-network
cp /dds/desktop/dds-decoder.inc libavcodec/
sed -i '/^M2MDEC(h264,/c#include "dds-decoder.inc"
 /^M2MDEC(hevc,/d' libavcodec/v4l2_m2m_dec.c
grep -q "^#define _GNU_SOURCE" libavcodec/v4l2_m2m_dec.c || sed -i "1i#define _GNU_SOURCE" libavcodec/v4l2_m2m_dec.c
grep -q "^OBJS += elbg.o" libavcodec/Makefile || echo "OBJS += elbg.o" >>libavcodec/Makefile
make -j7 libavcodec/libavcodec.so
install -s libavcodec/libavcodec.so /dds/work/libavcodec.so.61
