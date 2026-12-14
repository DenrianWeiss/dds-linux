#!/bin/bash
set -euo pipefail
cd /dds
mkdir -p /android/{system,apex}
debugfs -R "rdump /system/lib64 /android/system" work/system_a.raw
debugfs -R "dump /system/apex/com.android.runtime.apex /android/runtime.zip" work/system_a.raw
python3 -c "import zipfile;zipfile.ZipFile('/android/runtime.zip').extract('apex_payload.img','/android')"
debugfs -R "rdump / /android/apex" /android/apex_payload.img
python3 scripts/android-audio.py
