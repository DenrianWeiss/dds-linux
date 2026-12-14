#!/bin/bash
set -e
export DEBIAN_FRONTEND=noninteractive
echo 'deb http://mirrors.tuna.tsinghua.edu.cn/debian trixie main contrib non-free-firmware' >/etc/apt/sources.list
rm -f /etc/apt/sources.list.d/debian.sources
echo 'Acquire::Retries "4";' >/etc/apt/apt.conf.d/80retry
apt-get update
apt-get install -y --no-install-recommends ca-certificates
sed -i s,http:,https:, /etc/apt/sources.list
echo 'deb https://mirrors.tuna.tsinghua.edu.cn/debian-security trixie-security main contrib non-free-firmware' >>/etc/apt/sources.list
apt-get update
apt-get install -y --no-install-recommends systemd-sysv systemd-timesyncd udev dbus-x11 dbus-user-session libpam-systemd sudo locales tzdata kmod e2fsprogs dosfstools exfatprogs util-linux fdisk procps iproute2 iputils-ping curl less nano bash-completion network-manager wpasupplicant bluez rfkill alsa-utils pipewire-audio rtkit pavucontrol xserver-xorg-core xserver-xorg-input-libinput x11-xserver-utils x11-utils xinput xinit xauth xterm libgl1-mesa-dri mesa-utils mangohud libdrm-tests evtest libinput-tools plasma-desktop plasma-workspace kwin-x11 plasma-nm plasma-pa bluedevil kscreen dolphin konsole systemsettings polkit-kde-agent-1 breeze plasma-integration fcitx5-frontend-qt6 qt6-wayland powerdevil plasma-systemmonitor lightdm lightdm-gtk-greeter at-spi2-core libzinnia0 tegaki-zinnia-simplified-chinese fonts-noto-cjk fonts-noto-color-emoji fonts-dejavu-core fcitx5 fcitx5-chinese-addons fcitx5-frontend-gtk3 fcitx5-frontend-gtk4 fcitx5-frontend-qt5 fcitx5-config-qt im-config firefox-esr upower udisks2 gvfs ntfs-3g kexec-tools device-tree-compiler joystick usbutils i2c-tools mpv ffmpeg gnome-network-displays iw gstreamer1.0-plugins-ugly gstreamer1.0-libav gstreamer1.0-tools gstreamer1.0-x gstreamer1.0-plugins-bad gstreamer1.0-plugins-good gstreamer1.0-pulseaudio dnsmasq-base
