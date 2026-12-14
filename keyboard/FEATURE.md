# 下屏虚拟键盘、触摸板和主题


- `desktop/dds-keyboard`
- `desktop/dds-keyboard.desktop`
- `scripts/test-keyboard.py`
- `scripts/keyboard.exp`

短按中间键（原始 F11）切换窗口。键盘使用 GTK 3 和 XTest，不抢走当前输入框焦点。键盘、触摸板和共存三种布局均支持三套主题。语言键通过 fcitx5-remote 切换拼音与英文。X11 下通过 scripts/keyboard.exp 测试。依赖系统的 Fcitx 5、拼音插件、GTK 3、PyGObject、Cairo、libXtst 和 xdotool。

- `desktop/71-dds-keyboard.rules` 仅将下屏触控开放给活动座席。键盘打开时独占下屏事件节点，关闭或退出后由内核自动释放。上屏继续使用 X11 输入。窗口关闭前同步运行 dds-layout --touch-only 恢复下屏坐标。
- PC 排列，顶部候选栏通过 [Fcitx 5 Kimpanel 接口](https://github.com/fcitx/fcitx5/blob/master/src/ui/kimpanel/kimpanel.cpp) 显示真实候选，左右按钮翻页。单按 Meta 打开 Plasma 启动器，长按再按其他键输入组合键。
- 触摸板支持单指移动、轻点、双击第二次按住拖动、双指点按右键、两指横纵滚动、捏合缩放和三指横扫切换窗口。缩放取决于应用是否支持 Ctrl 加减号。

左上角齿轮打开内嵌设置。布局和主题卡片即时生效，返回箭头或完成键回到输入界面。共存模式在候选栏下方放置六行全宽 PC 键盘，再下方为 936 × 206 的触摸板。
