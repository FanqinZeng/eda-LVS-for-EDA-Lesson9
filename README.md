# LVS 第 9 课 · 从引脚到引擎判定

**四条网都能匹配，接线就正确吗？** 沿着一个栅极，从版图查到原理图，再看 LVS 引擎怎样核对六个引脚、九个基准数值和最终比较结果。

**[打开在线课堂](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/)** · [English](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/?lang=en) · [中文讲义](./zh-guide.pdf) · [中文课件](./zh-slides.pdf) · [English guide](./en-guide.pdf) · [English slides](./en-slides.pdf)

[下载完整课程](https://github.com/FanqinZeng/eda-LVS-for-EDA-Lesson9/archive/refs/heads/main.zip) · [中文视频，约 6 分钟](./lesson.mp4) · [中文配音](./zh.mp3) · [English audio](./en.mp3)

**教师资源**　[在线阅读 Skill 手册](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/lesson-skill-kit/) · [查看 7 个 Skill 源文件](./lesson-skill-kit/) · [下载完整 Skill 套件](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/lesson-skill-kit/EDA-Skills.zip)

完整解压后，用浏览器打开 [index.html](./index.html)，保留同目录的音视频。MP4 展示原例。要自己接线，请在网页中把引脚亮点横拖到目标网络列。松手后，后续动画、字幕和讲解会按新接线更新。改动后的配音使用系统朗读，设备不支持时可看字幕。

## 课程导航

[01 课程概览](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#overview) · [02 交互视频](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#video) · [03 图文精讲](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#lesson) · [04 算法演示台](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#steps-demo) · [05 自由实验室](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#free-lab)

[06 分级挑战](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#challenges) · [07 在线编程](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#code) · [08 课后自测](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#quiz) · [09 知识总结](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#summary) · [10 资源中心](https://fanqinzeng.github.io/eda-LVS-for-EDA-Lesson9/#resources)

直接进入图文精讲可从头手算。算法演示台可以来回单步，观察伪代码、图形与中间量一起变化。自由实验室能从主课读取当前设计，固定参照，再把结果送回播放器续讲。四级挑战和八题自测单独计分，选错后可以回看相关讲解。课堂笔记与编程草稿保存在本机浏览器中。

## 编程与离线练习

在线课堂首次运行时按需加载本站的 Python 运行时。起始程序故意保留两处待修复的判断。可把自由实验室的输入加入测试。参考程序、练习、原始算例和字幕可在资源中心下载。

在解压后的目录运行 `python3 -m http.server 8000 --bind 127.0.0.1`，访问 [本机课程](http://127.0.0.1:8000/) 即可使用浏览器编程环境。也可以用 Python 3.9 或更新版本直接执行 [练习](./coding/practice.py) 与 [参考解](./coding/solution.py)。双击 HTML 时，浏览器会限制编程运行时的加载，其他教学活动可直接使用。

运行环境采用 [Pyodide](./coding/pyodide/README.txt)，附 [MPL 2.0](./coding/pyodide/LICENSE) 与 [CPython 许可](./coding/pyodide/LICENSE-CPython.txt)。

## 只改一根线

1. 从原例进入「课程目录」里的「追踪一个引脚」。找到上管的栅极 `X0.G`。
2. 先猜，把它从 `net_a` 拖到 `net_y`，匹配的网络数会减少吗？引擎还能通过几项？
3. 拖动后打开「逐项复核」，查看最后三行「匹配的网络」「差异数」「逐脚比对通过」。把这只脚拖回 `net_a` 再查一次。

<details>
<summary>看结果和原因</summary>

另外五个正确引脚仍然覆盖四条网。可是 `net_y` 映射到输出 `y`，原理图中 `mn1.G` 要接输入 `a`。这一个错脚会使差异数从 0 变成 1，也会让最终比较失败，因此十项只过八项。接回后十项全过。

</details>

## 两次都过八项，错的还是同一脚吗？

原例第 37 步「错脚数与通过项数」先让你估计分数。揭晓后，按列比较六个引脚的应接网络、上例和本例。找到上例接错的栅极和本例接错的两个源极，再看第 9 项和第 10 项分别检查什么。

自己试一次。先把 `X0.G` 接到 `net_y`，进入「进阶实验」。把它修回 `net_a`，再将 `X1.G` 接到 `net_y`。核对两处改动，点「用当前结果续讲」。即使没过关也能带回接线。回看「错脚数与通过项数」，找出哪一列修好了，哪一列新出错了。撤销可回到进入实验前的接线。

## 每列脚数一样，十项检查的结果会变吗？

展开播放区底部的「对照预测」。先答 A，再点「试试对照 B」。只交换 X0 的栅极和漏极接线，两个源极保持不动。先数 a 和 y 各接几脚，再对照原理图检查具体是哪几脚。最后两项检查分别要求什么？

两题都答过后，画面并列给出两次接线和通过项数。试着只修一脚，再修另一脚，观察哪一步改变了得分。点「返回我的进度」可回到进入对照前的画面和作答。原片第 37 步把十项检查分成前八项、第九项和第十项，逐一说明为什么错接一脚和两脚能得到相同分数。

## 用自己的接线出题

把 X0.G 从 net_a 接到 net_y，点播放区的「用这组数据出题」。两个源极都对，能说明六个引脚都对吗？逐行对比实际网络与目标，再分别判断第九项的差异数和第十项的比较结果。答完点「继续推导」核对。

在题目里把 X0.G 拖回 net_a，试着再答一次。进阶实验还可构造每列引脚数都吻合却有两脚接错的例子。表中的实际通过项数与本关达成情况分别显示。

用「跳到预测题」重做任一题，用「撤销」回到上一次接线。点 **English** 切换语言，点 **CC** 显示双语字幕。

本例用教材标注识别器件和提取网络。教材来自 Yongfu Li 的 [EDA Learning · LVS engine pass](https://github.com/yongfu-li/eda-learning/blob/003bcd49e3794e6cfd2680181cdbd347d673ad07/courses/learn_lvs/module04-01-lvs-engine/README.md)，原教材采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。FanqinZeng 改编互动演示与讲解。
