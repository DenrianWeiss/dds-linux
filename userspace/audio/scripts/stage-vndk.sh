#!/bin/bash
set -eu
mkdir -p /android/vndk
debugfs -R 'dump /apex/com.android.vndk.v34.apex /android/vndk.zip' work/system_ext_a.raw
python3 -c "import zipfile;zipfile.ZipFile('/android/vndk.zip').extract('apex_payload.img','/android/vndk')"
debugfs -R 'rdump /lib64 /android/vndk' /android/vndk/apex_payload.img
