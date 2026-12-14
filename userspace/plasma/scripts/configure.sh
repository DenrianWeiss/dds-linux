#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get install -y --no-install-recommends xserver-xorg-video-dummy python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0 xfonts-base libnotify-bin xdotool
printf 'zh_CN.UTF-8 UTF-8\nen_US.UTF-8 UTF-8\n' >/etc/locale.gen
locale-gen
echo LANG=zh_CN.UTF-8 >/etc/default/locale
echo Asia/Shanghai >/etc/timezone
ln -sfn /usr/share/zoneinfo/Asia/Shanghai /etc/localtime
echo 'Debian 13 ARM64 • RG DDS' >/etc/dds-release
echo 'LABEL=DDS_ROOT / ext4 defaults,noatime 0 1' >/etc/fstab
id dds >/dev/null 2>&1 || useradd -m -s /bin/bash -G sudo,audio,video,render,plugdev,netdev,dialout dds
echo "dds:$(cat /dds/work/password)" | chpasswd
passwd -l root
install -m755 desktop/dds-layout /usr/local/bin/
install -m644 desktop/dds-layout.json /etc/
install -m755 desktop/dds-usb /usr/local/sbin/
install -m644 desktop/dds-usb.service /etc/systemd/system/
install -m755 desktop/dds-hardware /usr/local/sbin/
install -m644 desktop/dds-hardware.service /etc/systemd/system/
mkdir -p /etc/lightdm/lightdm.conf.d /etc/X11/xorg.conf.d /etc/systemd/logind.conf.d /etc/xdg/autostart
cat >/etc/lightdm/lightdm.conf.d/50-dds.conf <<'END'
[LightDM]
logind-check-graphical=false

[Seat:*]
autologin-user=dds
autologin-user-timeout=0
user-session=plasmax11
autologin-session=plasmax11
display-setup-script=/usr/local/bin/dds-layout
END
cat >/etc/X11/xorg.conf.d/20-dds.conf <<'END'
Section "Device"
 Identifier "RG DDS"
 Driver "modesetting"
 Option "AccelMethod" "none"
 Option "SWcursor" "true"
EndSection
Section "Extensions"
 Option "MIT-SHM" "Disable"
EndSection
END
cat >/etc/systemd/logind.conf.d/dds.conf <<'END'
[Login]
HandleLidSwitch=lock
HandlePowerKey=ignore
END
cat >/etc/environment <<'END'
GTK_IM_MODULE=fcitx
QT_IM_MODULE=fcitx
XMODIFIERS=@im=fcitx
QT_X11_NO_MITSHM=1
END
mkdir -p /home/dds/.config/{fcitx5,autostart} /home/dds/Desktop
cat >/home/dds/.config/fcitx5/profile <<'END'
[Groups/0]
Name=Default
Default Layout=us
DefaultIM=pinyin

[Groups/0/Items/0]
Name=keyboard-us
Layout=

[Groups/0/Items/1]
Name=pinyin
Layout=

[GroupOrder]
0=Default
END
echo 'run_im fcitx5' >/home/dds/.xinputrc
cat >/home/dds/.config/autostart/dds.desktop <<'END'
[Desktop Entry]
Type=Application
Name=RG DDS
Exec=sh -c "sleep 3; /usr/local/bin/dds-layout --session"
END
cat >/home/dds/.config/kwinrc <<'END'
[Compositing]
Enabled=false
[Windows]
Placement=Centered
END
cat >/home/dds/.config/kscreenlockerrc <<'END'
[Daemon]
Autolock=false
LockOnResume=false
END
cat >/home/dds/.config/kdeglobals <<'END'
[General]
font=Noto Sans CJK SC,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
[Icons]
Theme=breeze
END
cat >/home/dds/.config/ksmserverrc <<'END'
[General]
loginMode=emptySession
END
printf '[Basic Settings]\nIndex=None\n' >/home/dds/.config/baloofilerc
printf 'QT_QUICK_BACKEND=software\n' >>/etc/environment
cat >/usr/share/applications/dds-layout.desktop <<'END'
[Desktop Entry]
Name=重新对齐双屏触控
Type=Application
Exec=dds-layout
Icon=video-display
Categories=Settings;
END
chown -R dds:dds /home/dds
systemctl enable dds-usb dds-hardware NetworkManager bluetooth
ln -sfn /lib/systemd/system/lightdm.service /etc/systemd/system/display-manager.service
systemctl set-default graphical.target
dpkg-query -W >/dds/out/packages.txt
apt-get clean
