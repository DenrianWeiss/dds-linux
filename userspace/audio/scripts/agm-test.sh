#!/bin/bash
set -eu
r=/run/agm
mount --make-rprivate /
for n in proc sys dev/snd dev/dma_heap dev/aud_pasthru_adsp dev/msm_audio_ion dev/msm_audio_ion_cma dev/null dev/urandom dev/zero; do
 if [ ! -d "/$n" ]; then touch "$r/$n"; fi
 mount --bind "/$n" "$r/$n"
done
timeout -k 2 8 /run/dds-inbox/dds-strace -f -s 96 -e trace=%file,ioctl -o /run/agmtrace env LD_LIBRARY_PATH=/vendor/lib64:/system/lib64 LD_PRELOAD=/vendor/lib64/agm-init.so chroot "$r" /vendor/bin/agmplay /tmp/silence.wav -D 100 -d 100 -i MI2S-LPAIF-RX-SECONDARY -dkv 0xA2000001 -dppkv 0xAC000002 -skv 0xA100000E
