# RG DDS Toolkit

Flashing Guide:

**Important notice: Before flashing, use QCOM firehose or other ways to back up your partitions, and user data, if you know nothing about them, ask someone else to flash this for you!**

1. Download following files from release: 

- boot_b.img
- init_boot_b.img
- dds_rootfs.ext4.zst

2. Plug in a SD card that is larger than 8GiB, boot to android and format the card to exFAT

3. Decompress dds_rootfs.ext4.zst into dds_rootfs.ext4

4. Reboot device into fastboot, either via adb or via button

5. Flash:

```bash
fastboot flash boot_b boot_b.img
fastboot flash init_boot_b init_boot_b.img
fastboot fastboot set_active b
fastboot reboot
```

And profit.


