#!/bin/bash
# Build loopback USB and PCI SDHCI against the actual kernel without modifying it.
set -eu
mkdir -p /usbtest
cd /usbtest
cp /src/drivers/usb/gadget/udc/dummy_hcd.c .
cp /src/drivers/mmc/host/{sdhci-pci*.c,sdhci*.h,cqhci*.h,cqhci-core.c,cqhci-crypto.c} .
cat >Makefile <<'END'
obj-m += dummy_hcd.o sdhci-pci.o cqhci.o
sdhci-pci-y := sdhci-pci-core.o sdhci-pci-o2micro.o sdhci-pci-arasan.o sdhci-pci-dwc-mshc.o sdhci-pci-gli.o
cqhci-y := cqhci-core.o cqhci-crypto.o
END
make -C /release M=/usbtest ARCH=arm64 LLVM=-19 -j4 modules
cp dummy_hcd.ko cqhci.ko sdhci-pci.ko /release/drivers/usb/class/cdc-acm.ko /dds/work/
llvm-strip-19 -g /dds/work/{dummy_hcd,cdc-acm,cqhci,sdhci-pci}.ko
