# SD 安装、离线检查和关机卸载


- `desktop/dds-install-card`
- `desktop/dds-shutdown`
- `desktop/dds-exitrd`
- `desktop/dds-exitrd.service`
- `scripts/disk.sh`
- `scripts/usb-root.sh`
- `scripts/check-card.sh`
- `scripts/test-exfat.py`
- `scripts/exfat.exp`
- `scripts/test-card-check.py`
- `scripts/persist-copy.py`
- `scripts/stage-kde-card.sh`
- `scripts/finish-kde-card.sh`

## 首次从 SD 启动

上屏显示账号和容量，下屏是触摸键盘。USB 临时试用跳过向导。已有系统不需要再次刷机。

1. 保留当前用户名时，密码和确认密码都留空可沿用原密码。更改用户名时请设置新密码，两次输入须相同。密码支持 6 至 96 个可打印英文字符，不含冒号。账号保留 sudo 权限。改名前先退出串口登录。
2. 选择容量。点「手动输入」，在下屏输入目标总容量（整数 GiB，例如 64），点「确定」后核对上屏数值。整卡版默认扩到可用上限，只处理匹配镜像标识的单分区 SD 卡。exFAT 版只扩大系统文件，空间充足时默认至少 16 GiB，扩容时保留至少 1 GiB 空闲空间。可选择保持原容量，不支持缩小。
3. 点「下一步」核对，再点「应用并重启」。请保持供电，不要拔卡。大容量扩容可能需要数十分钟。重启后再次选择 **SD Boot** 进入 KDE，未操作仍默认进入 Android。
4. 设置成功后不会再次自动弹出。需要重设时从 KDE 应用菜单启动「系统初始化」，确认并输入当前 sudo 密码，下次 SD 启动生效。手动使用离线初始化命令创建的系统已完成配置，首次登录直接进入桌面。

exFAT 系统文件每次扩展 32 MiB，写入并同步成功后刷新进度。百分比按新增容量计算。速度和预计剩余时间按最近约 8 秒的写入量估算，不包含后续文件系统校验、设置账号和重启。超过 4 秒没有新数据时会显示「等待写入」。整卡版直接调整分区和文件系统，仅显示当前阶段。

修改账号或密码后，电脑上的串口脚本仍会读取原 work/username 和 work/password。若需使用，请在电脑上同步更新这两个本地文件并限制为本人可读写。

desktop/dds-firstboot.service 在 LightDM 前启动独立 X 会话。setup.py 核验根设备并负责扩容和账号设置。wizard.py 以 lightdm 用户运行。pending 表示尚未完成，complete 表示已设置，finish-grow 仅用于重启后补齐 ext4 扩容。手动入口为 dds-setup-next。

[虚拟 SD 卡扩容界面](firstboot-progress.png)中的速度来自虚拟机。运行 python3 scripts/test-firstboot.py 可测试分块边界、写入进度、速度估算、空间不足和同步失败。
