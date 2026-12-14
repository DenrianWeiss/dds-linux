#!/bin/bash
set -euo pipefail
r=$1
user=$2
old=${3:-dds}
[[ $old =~ ^[a-z][a-z0-9_-]{0,30}$ ]]
[[ $user =~ ^[a-z][a-z0-9_-]{0,30}$ && $user != root ]]
[[ -f $r/etc/dds-release && $(chroot "$r" id -u "$old") == 1000 ]]
if [[ $user != "$old" ]]; then
    ! chroot "$r" getent passwd "$user" || exit 1
    chroot "$r" usermod -l "$user" -d "/home/$user" -m "$old"
    chroot "$r" groupmod -n "$user" "$old"
    sed -i "s/^autologin-user=$old$/autologin-user=$user/" "$r/etc/lightdm/lightdm.conf.d/50-dds.conf"
    sed -i "s/^SocketUser=$old$/SocketUser=$user/" "$r/etc/systemd/system/dds-touch.socket"
    sed -i "s/getpwnam('$old')/getpwnam('$user')/g" "$r"/usr/local/sbin/dds-{touch,mic-check}
    sed -i "s/subject.user == \"$old\"/subject.user == \"$user\"/g" "$r"/etc/polkit-1/rules.d/49-dds-{profile,motion}.rules
fi
chroot "$r" usermod -aG sudo "$user"
chroot "$r" id -nG "$user" | grep -qw sudo
