# DDS 下屏键盘

![共存模式](preview/keyboard-preview.png)

[布局与主题](preview/keyboard-settings.png) · [手势与依赖](FEATURE.md)

在项目目录执行 make check 做静态检查。用 make install DESTDIR=/绝对路径/暂存目录 将程序、应用入口和仅针对 fts_ts_sec 的 udev 规则放入新的暂存目录。正式部署使用整机组装流程。

本机的触控坐标和六行键盘按 960×720 下屏设计。需要 GTK 3、PyGObject、Cairo、X11、xdotool、Fcitx 5 与 KDE Plasma。机身键事件来自 userspace/plasma 的 dds-buttons，退出时由 userspace/display 的 dds-layout 恢复下屏触控。scripts/test-keyboard.py 仅在隔离的虚拟机里发送测试输入。

### 输入与游戏

在键盘左上角点齿轮。两个摇杆开关默认关闭，独立保存。

- **摇杆鼠标**　左摇杆移动，右摇杆横纵滚动，L1、R1 分别为左右键。隐藏键盘后仍生效，下次登录自动恢复。手动关闭才退出。
- **双摇杆输入**　返回键盘或共存布局，左杆移动蓝框，右杆移动橙框。L2、R2 或按下对应摇杆确认。两侧在中间有重叠区域。两个开关同时打开时，显示键盘优先选键，隐藏后恢复桌面鼠标。
- **手写**　在输入框获得焦点后打开手写，每次写一个简体汉字，点顶部候选上屏，可翻页和撤销。
- **语音输入**　先在应用菜单里打开「内置麦克风」，再选中输入框，进入语音输入并点「开始听写」。点停止或等待 20 秒，确认文字后点「输入」。本地普通话识别，不保存录音。使用后在麦克风窗口结束采集。
- **游戏**　进入 Steam 或模拟器前，关闭摇杆鼠标并收起键盘，同时退出其他手柄映射工具。映射期间系统会独占内置手柄。KDE 会话向 SDL2 提供 RG DDS 映射，扳机为数字键。Steam Input 可能使用自己的配置，进 Steam 后请在设置的控制器测试页检查按键和轴。

### 单独安装的依赖

在 Debian 13 arm64 上使用默认 /usr/local 前缀。安装 libzinnia0、tegaki-zinnia-simplified-chinese、pipewire-bin 与 curl。摇杆复用 userspace 中的 /usr/local/bin/dds-map，内置麦克风依赖 dds-mic.service。使用 make speech DESTDIR=/绝对路径/暂存目录 获取并校验 Vosk 0.3.45 ARM64 库和 small-cn-0.22 模型（Apache-2.0）。整机构建自动完成这一步。语音样例测试使用 python3 scripts/test-recognition.py 样例.raw，要求单声道、16 kHz、16 位小端有符号 PCM。

双光标交互参考 [Valve 的 Steam Deck 键盘说明](https://www.steamdeck.com/en/news?p=150&wptouch_preview_theme=enabled)，在 RG DDS 上改用双摇杆。语音模型来自 [Vosk](https://alphacephei.com/vosk/models)。

手写和语音确认后通过剪贴板粘贴。程序会尝试恢复之前的纯文本，图片和富文本格式无法恢复。桌面剪贴板历史可能保留输入的文字，请避免输入敏感信息。

### 带壳截图

下屏中间键 → 齿轮 → 带壳截图。键盘自动收起，约 0.75 秒后抓取两屏。PNG 存在 ~/Pictures/DDS/，外框透明，含 1200×720 上屏和 960×720 下屏。截图会包含当时的桌面内容，请注意隐私。

[带壳示例](preview/frame-preview.png)使用测试画面。单独安装时需要 userspace/video 中的 dds-frame 和 dds-capture，另需 python3-cairo、ffmpeg 和 libnotify-bin。
