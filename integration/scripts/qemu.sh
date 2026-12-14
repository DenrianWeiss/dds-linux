#!/bin/bash
set -e
args=()
if [ "${DDS_TEST_CARD:-}" = virtio ];then
 args+=(-drive "file=work/install-test.raw,format=raw,if=none,id=card,snapshot=on" -device virtio-blk-device,drive=card)
elif [ "${DDS_TEST_CARD:-}" = 1 ];then
 args+=(-drive "file=work/install-test.raw,format=raw,if=none,id=card,snapshot=on" -device sdhci-pci -device sd-card,drive=card)
fi
if [ -f "${DISK:-out/dds-sd.img}" ]; then
 args+=(-drive "file=${DISK:-out/dds-sd.img},format=raw,if=none,id=sd,snapshot=on")
 if [ "${SDHCI:-0}" = 1 ]; then
    args+=(-device sdhci-pci -device sd-card,drive=sd)
 else
    args+=(-device virtio-blk-device,drive=sd)
 fi
fi
exec qemu-system-aarch64 -accel "${ACCEL:-tcg}" -machine virt,gic-version=3 -cpu "${CPU:-max}" -m "${MEMORY:-4096}" -smp 2 -nographic -no-reboot -net none -monitor none -kernel "${IMAGE:-out/Image}" -initrd "${INITRD:-out/dds.cpio.gz}" -append "earlycon=pl011,0x9000000 console=ttyAMA0 loglevel=7 dds.test=${1:-l} rw ${EXTRA:-}" "${args[@]}"
