#!/bin/bash
# Check the native Vulkan WSI on both internal monitors in the default layout.
set -euo pipefail
export LC_ALL=C
xrandr --current |grep -q 'DSI-2 connected 960x720+120+720'
test "$EUID" -ne 0
test -n "${VK_DRIVER_FILES:-}"
find_cube() {
    xwininfo -root -tree |awk '/\(has no name\): \(\).* 638x478[+]/ {print $1}'
}
test -z "$(find_cube)"
for api in xcb xlib; do
    timeout 20 "${VKCUBE:-vkcube}" --wsi "$api" --width 638 --height 478 --c 200 --suppress_popups &
    pid=$!
    for i in {1..25}; do
        win=$(find_cube)
        if [[ $win ]]; then break; fi
        sleep .08
    done
    [[ $win =~ ^0x[0-9a-f]+$ ]]
    sleep .3
    for pos in 100 820 100; do
        kill -0 "$pid"
        [[ $(find_cube) == "$win" ]]
        xdotool windowmove "$win" 275 "$pos"
        sleep .45
        y=$(xwininfo -id "$win" |awk '/Absolute upper-left Y/ {print $4}')
        echo "$api Y=$y"
        (( y>=pos-30 && y<=pos+40 ))
    done
    wait "$pid"
    echo "$api completed 200 frames"
done
