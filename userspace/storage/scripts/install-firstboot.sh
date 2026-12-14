#!/bin/bash
set -euo pipefail
r=${1:?target root required}
test -f "$r/etc/dds-release"
install -Dm755 desktop/firstboot "$r/usr/local/lib/dds/firstboot"
install -Dm644 desktop/setup.py "$r/usr/local/lib/dds/setup.py"
install -Dm644 desktop/wizard.py "$r/usr/local/lib/dds/wizard.py"
install -Dm755 desktop/dds-setup-next "$r/usr/local/sbin/dds-setup-next"
install -Dm644 desktop/dds-setup.desktop "$r/usr/share/applications/dds-setup.desktop"
install -Dm755 scripts/dds-init-card "$r/usr/local/sbin/dds-init-card"
install -Dm755 scripts/dds-account.sh "$r/usr/local/lib/dds/account.sh"
install -Dm644 desktop/dds-firstboot.service "$r/etc/systemd/system/dds-firstboot.service"
mkdir -p "$r/etc/systemd/system/multi-user.target.wants"
ln -sfn ../dds-firstboot.service "$r/etc/systemd/system/multi-user.target.wants/dds-firstboot.service"
install -d -m700 "$r/var/lib/dds-setup"
touch "$r/var/lib/dds-setup/pending"
