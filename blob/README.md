# RG DDS stock boot files

These artifacts are extracted from original system using firehose programmer.

| File | Desc |
| --- | --- |
| `xbl_s_devprg_ns.melf` | Firehose Loader |
| `boot_*.img` | Stock Android kernel and boot header. |
| `init_boot_*.img` | Stock Android init ramdisk. |
| `vendor_boot_*.img` | Vendor ramdisk and base device trees. |
| `dtbo_*.img` | Board-specific device tree overlays. |

The kosldr build uses the slot B boot pair. For recovery, match the device,
firmware version and slot. Keep each boot pair together.

Decompress the images before use. The Firehose programmer is uncompressed.
Run these commands in this directory to verify, extract and check the original files.

```sh
shasum -a 256 -c SHA256SUMS
zstd -dc RG-DDS-stock-images.tar.zst | tar -xf -
shasum -a 256 -c SHA256SUMS.raw
```
