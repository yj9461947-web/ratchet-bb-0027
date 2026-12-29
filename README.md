# 三次传递　RATCHET

左侧的 Joi 把扳手抛给 Kit。对面检查套筒，反手抛回来。第三次，黄柄在空中翻过两圈，接稳后窗外的飞船才展开太阳帆。看舷窗下的三盏灯，每次接住都会点亮一盏。

![第 444 帧，第三次传递到达最高点，前两盏灯已亮](./S07_0444.png)

**27 秒 · 9 镜 · 24 fps · 648 帧 · 1280 × 720 · 无声**

[播放版与原始序列](https://github.com/yj9461947-web/ratchet-bb-0027/releases/tag/v1.0.0) · [Blender 工程](./RATCHET.blend) · [分镜表](./shotlist.csv) · [制作与授权](./RIGHTS.md)

## 从哪里看

先下载发行版中的 `RATCHET-00-core.zip`。解压后播放 `07_output/RATCHET.mp4`。每个镜头的低码率小样、首中尾三联图和原图与成片对照都在 `08_preview` 下。要取所有 16 位 RGB PNG，请把同版本的全部 `RATCHET-S` 分包解压到同一父目录，合并 RATCHET 文件夹。GitHub 的自动源码包只含仓库文件。

| 镜头 | 出手 | 最高点 | 接住 | 运动 |
|---|---:|---:|---:|---|
| S02 | 97 | 117 | 137 | 左至右，转一圈，柄心高 1.893 米 |
| S05 | 260 | 282 | 304 | 右至左，反转一圈，高 2.016 米 |
| S07 | 420 | 444 | 468 | 左至右，转两圈，高 2.150 米 |

每段都保留起手与接回，同一段内没有切镜。S03 和 S04 交代握柄与内六角。S06 压腕准备再抛，S08 示意，S09 拉远至舱窗全景。

## 编辑场景

在 Blender 4.5.18 LTS 中打开 RATCHET.blend，保持脚本自动运行关闭。通过时间线标记查找九台相机。两位技师各有一套 15 骨绑定，`Grip.R` 与 `Grip.L` 对应接触点。`Tool | flight controller` 控制整把扳手。单位为米，比例为 1。建议另存副本再修改动作。

## 复查

在仓库根目录执行下列命令。可将 blender 替换为本机可执行文件位置。

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 11 RATCHET.blend -P verify_motion.py
```

[动作记录](./motion_checks.json)检查 519 帧握持与 129 帧离手。三段飞行连同出手、接住共 135 帧，每帧向套筒发射四条检测射线。统计只涵盖指定采样点。[迁移记录](./portable.json)来自同一电脑的空目录重开，单独放入工程并使用 CPU 复渲第 444 帧。

在发行包的 RATCHET 根目录中，可根据下载范围选择以下命令。第一行核对核心包，第二行核对全套文件。

```sh
python -B verify_files.py --core
python -B verify_files.py
```

本件由 AI 辅助制作，未使用外部影像或音频。[第三方工具与许可依据](./THIRD-PARTY.csv) · [范围说明](./SCOPE.md)
