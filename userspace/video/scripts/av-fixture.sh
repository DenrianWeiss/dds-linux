#!/bin/bash
set -euo pipefail
cd /dds
for codec in h264 hevc; do
    options=(-c:v libx264 -preset veryfast -x264-params threads=2:keyint=24:bframes=2)
    if [ "$codec" = hevc ]; then
        options=(-c:v libx265 -preset veryfast -x265-params pools=2:frame-threads=2:keyint=24:bframes=2:log-level=error -tag:v hvc1)
    fi
    ffmpeg -hide_banner -loglevel error -y -f lavfi -i testsrc2=size=1280x720:rate=24 -f lavfi -i anullsrc=sample_rate=48000:channel_layout=stereo -t 3 -pix_fmt yuv420p "${options[@]}" -c:a aac -movflags +faststart work/dds-"$codec".mp4
done
tar -C work -cf work/av-sample.tar dds-{h264,hevc}.mp4
