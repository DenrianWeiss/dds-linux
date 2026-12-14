#!/bin/bash
# Compare with check-wlan.py output without collecting network identifiers.
set -euo pipefail
manifest=$(realpath "$1")
test "$(wc -l <"$manifest")" -eq 76
test "$(awk '{print $2}' "$manifest" |sort -u|wc -l)" -eq 76
test "$(grep -Ec '^[a-f0-9]{64}  (qca6750/[a-zA-Z0-9_-]+[.][a-zA-Z0-9]+|wlan/qca_cld/qca6750/WCNSS_qcom_cfg.ini|icnss2.ko|qca_cld3_qca6750.ko)$' "$manifest")" -eq 76
cd /usr/lib/firmware
grep -E '  (qca6750/|wlan/qca_cld/qca6750/)' "$manifest" |sha256sum --strict --quiet -c -
cd "/usr/lib/modules/$(uname -r)/extra"
grep -E '  (icnss2|qca_cld3_qca6750)\.ko$' "$manifest" |sha256sum --strict --quiet -c -
echo "Verified $(wc -l <"$manifest") factory WLAN files"
