#!/bin/bash
# Offline synthetic stream only. No display, sound device or network access.
set -euo pipefail
for element in ximagesrc pulsesrc intervideosink rtpmp2tpay; do
    gst-inspect-1.0 "$element" >/dev/null
done
tmp=$(mktemp -d)
trap 'rm -f "$tmp/test.ts"; rmdir "$tmp"' EXIT
gst-launch-1.0 -q -e mpegtsmux name=mux ! filesink location="$tmp/test.ts" \
    videotestsrc num-buffers=60 ! video/x-raw,width=1280,height=720,framerate=30/1,format=I420 ! \
    x264enc tune=zerolatency speed-preset=ultrafast ! h264parse ! queue ! mux. \
    audiotestsrc wave=silence num-buffers=94 ! audio/x-raw,rate=48000,channels=2 ! \
    voaacenc ! aacparse ! queue ! mux.
ffmpeg -v error -xerror -i "$tmp/test.ts" -map 0:v -map 0:a -f null -
streams=$(ffprobe -loglevel error -count_frames -show_entries stream=codec_name,nb_read_frames,width,height,sample_rate,channels -of csv=p=0 "$tmp/test.ts")
echo "$streams"
grep -qx 'h264,1280,720,60' <<<"$streams"
grep -qx 'aac,48000,2,94' <<<"$streams"
