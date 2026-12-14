#!/bin/bash
# On the DDS as desktop user after extracting av-sample.tar to /run.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/{hw,sw}.md5; rmdir "$tmp"' EXIT
for v in h264 hevc; do
    movie=/run/dds-$v.mp4
    for start in 0 1.5; do
        common=(-nostdin -v error -ss "$start")
        output=(-i "$movie" -an -pix_fmt nv12 -f framemd5 -y)
        ffmpeg "${common[@]}" "${output[@]}" "$tmp/sw.md5"
        LD_LIBRARY_PATH=/opt/dds-video timeout 15 ffmpeg "${common[@]}" -c:v "${v}_v4l2m2m" "${output[@]}" "$tmp/hw.md5"
        cmp "$tmp/sw.md5" "$tmp/hw.md5"
        n=$(grep -c '^0,' "$tmp/hw.md5")
        [[ "$start:$n" == 0:72 || "$start:$n" == 1.5:36 ]]
        echo "$v start=$start identical frames=$n"
    done
    timeout 12 dds-video "$movie"
done
