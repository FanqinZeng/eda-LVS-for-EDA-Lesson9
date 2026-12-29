# LVS 第 9 课 · 从引脚到引擎判定

**四条网都能匹配，接线就正确吗？** 沿着一个栅极，从版图查到原理图，再看 LVS 引擎怎样核对六个引脚、九个基准数值和最终比较结果。

[下载完整课程](https://github.com/FanqinZeng/eda-LVS-for-EDA-Lesson9/archive/refs/heads/main.zip) · [中文视频，约 6 分钟](./lesson.mp4) · [中文配音](./zh.mp3) · [English audio](./en.mp3)

完整解压后，用浏览器打开 [index.html](./index.html)，保留同目录的音视频。MP4 展示原例。要自己接线，请在网页中把引脚亮点横拖到目标网络列。松手后，后续动画、字幕和讲解会按新接线更新。改动后的配音使用系统朗读，设备不支持时可看字幕。

## 只改一根线

1. 从原例进入「课程目录」里的「追踪一个引脚」。找到上管的栅极 `X0.G`。
2. 先猜，把它从 `net_a` 拖到 `net_y`，匹配的网络数会减少吗？引擎还能通过几项？
3. 拖动后打开「逐项复核」，查看最后三行「匹配的网络」「差异数」「逐脚比对通过」。把这只脚拖回 `net_a` 再查一次。

<details>
<summary>看结果和原因</summary>

另外五个正确引脚仍然覆盖四条网。可是 `net_y` 映射到输出 `y`，原理图中 `mn1.G` 要接输入 `a`。这一个错脚会使差异数从 0 变成 1，也会让最终比较失败，因此十项只过八项。接回后十项全过。

</details>

用「跳到预测题」重做任一题，用「撤销」回到上一次接线。点 **English** 切换语言，点 **CC** 显示双语字幕。

本例用教材标注识别器件和提取网络。教材来自 Yongfu Li 的 [EDA Learning · LVS engine pass](https://github.com/yongfu-li/eda-learning/blob/003bcd49e3794e6cfd2680181cdbd347d673ad07/courses/learn_lvs/module04-01-lvs-engine/README.md)，原教材采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。FanqinZeng 改编互动演示与讲解。
