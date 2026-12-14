#!/bin/bash
# Offline verification only. Never change flags, replay a journal, or repair.
set -euo pipefail
export LC_ALL=C
[[ $EUID == 0 && $# == 1 ]] || { echo 'Usage: sudo dds-check-card /dev/mmcblkNpM' >&2; exit 2; }
dev=$1
[[ $dev =~ ^/dev/(mmcblk[0-9]+)p[0-9]+$ ]] || exit 2
disk=${BASH_REMATCH[1]}
[[ -b $dev && $(cat "/sys/block/$disk/device/type") == SD ]] || exit 2
number=$(cat "/sys/class/block/${dev##*/}/dev")
[[ $number =~ ^[0-9]+:[0-9]+$ ]] || exit 2
exec 9<"/dev/$disk"
flock -n 9 || { echo 'SD device is busy' >&2; exit 3; }
# Also check mounts hidden from the current mount namespace.
for table in /proc/[0-9]*/mountinfo; do
    if grep -qsE "^[0-9]+ [0-9]+ $number " "$table"; then
        echo 'SD partition mounted. Boot USB RAM and leave it unmounted.' >&2
        exit 3
    fi
done
if compgen -G "/sys/class/block/${dev##*/}/holders/*" >/dev/null; then
    echo 'SD partition has active block users' >&2
    exit 3
fi
[[ $(blkid -p -o value -s TYPE "$dev") == exfat ]] || exit 2
flags=$(od -An -tu2 -j106 -N2 "$dev" |tr -d '[:space:]')
[[ $flags =~ ^[0-9]+$ ]] || exit 2
printf 'exFAT flags=0x%04x dirty=%d media_failure=%d\n' "$flags" "$((flags>>1&1))" "$((flags>>2&1))"
fsck.exfat -n "$dev" || { echo 'Outer exFAT check failed, skipping mount' >&2; exit 4; }
(( (flags & 4) == 0 )) || { echo 'Media failure flag set, skipping mount' >&2; exit 4; }
unshare --mount --propagation private /bin/bash -seu -o pipefail -- "$dev" <<'CHECK' || exit 5
work=$(mktemp -d /run/dds-check.XXXXXXXX)
cleanup() {
    if mountpoint -q "$work"; then umount "$work"; fi
    rmdir "$work"
}
trap cleanup EXIT
mount -t exfat -o ro,nosuid,nodev,noexec,noatime,umask=0077 "$1" "$work"
[[ ,$(findmnt -rn -M "$work" -o OPTIONS), == *,ro,* ]]
img="$work/dds-root.ext4"
if [[ -f $work/dds-kde.ext4 ]]; then img="$work/dds-kde.ext4"; fi
[[ -f $img && ! -L $img ]] || { echo "DDS image missing" >&2; exit 1; }
[[ $(blkid -p -o value -s TYPE "$img") == ext4 && $(blkid -p -o value -s LABEL "$img") == DDS_ROOT ]] || { echo "DDS_ROOT ext4 identity could not be verified" >&2; exit 1; }
# Read the file directly. Never create a writable loop or mount the inner ext4.
header=$(dumpe2fs -h "$img" </dev/null)
state=$(awk -F: '/^Filesystem state:/ {gsub(/^ +/,"",$2);print $2}' <<<"$header")
features=$(awk -F: '/^Filesystem features:/ {print $2}' <<<"$header")
printf 'DDS_ROOT ext4 state=%s\n' "$state"
e2fsck -fn "$img" </dev/null
if [[ $state != clean || -z $features || " $features " == *" needs_recovery "* ]]; then
    echo 'DDS_ROOT may require journal replay or offline recovery. No repairs performed.' >&2
    exit 1
fi
echo 'DDS_ROOT ext4 read-only check passed'
CHECK
if (( flags & 2 )); then
    echo 'exFAT dirty flag remains set. No repairs performed.' >&2
    exit 6
fi
echo 'SD exFAT and DDS_ROOT ext4 read-only checks passed'
