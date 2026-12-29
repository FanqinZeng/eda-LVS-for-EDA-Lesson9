# 不播放视频，能独立走完整门课吗

有独立导航的单页课程，先按学生真正要完成的动作列一份清单。十区课程可用下表。只做局部练习时，保留该课实际承诺的入口即可。检查器不要求固定个数、顺序或标题。

| 区域 | 适合选作检查对象的内容 |
| --- | --- |
| 概览 | 能进入教学活动的按钮 |
| 互动视频 | 播放控制与当前步骤 |
| 图文讲义 | 可见算例图或展开的公式 |
| 演示台 | 可单步执行的按钮 |
| 自由实验 | 修改后的真实输入值 |
| 挑战 | 可提交的设计或关卡按钮 |
| 编程 | 可编辑代码区 |
| 自测 | 已选选项的稳定标识 |
| 总结 | 速查表或纠错入口 |
| 资源 | 有实物的下载链接 |

[完整十区清单](../assets/ten-sections.json)可直接用于配套的 DRC 07、LVS 09 离线包。解压课程，安装 Playwright 与可用的 Chromium 浏览器，在 QA Skill 目录运行以下命令。可用 `--browser` 指定已有浏览器的可执行文件。

```sh
python3 scripts/check_sections.py /path/to/course/index.html assets/ten-sections.json --widths 320,1180
```

清单先选择实验预设并作答，再检查导航和切语是否改变实验输入、选择、主课步骤或播放进度。迁移时请按新页面修改选择器和初始操作。控制项与链接测试通过之后，仍须运行真实代码并验算至少一组计算结果。

## 一份最小试验

以下示例用于一个有测量区和资料区的间距练习。将 JSON 存为 `plan.json`。把页面中的间距从 7 改为 14，检查两处导航、输入保留和下载项。提交前扩展到本课所有承诺板块，选择器用稳定 ID 或属性。

```json
{
  "nav": "#nav",
  "sections": [
    {"id":"measure", "probe":"input", "interactive":true},
    {"id":"reference", "probe":"a[download]"}
  ],
  "seed": [{"selector":"#width", "fill":"14"}],
  "watch": [{"selector":"#width", "expected":"14"}],
  "assets": {"selector":"#reference a[download]", "required":["spacing.json"]}
}
```

用安装了 Playwright 和 Chromium 的 Python 环境，运行[板块检查器](../scripts/check_sections.py)。有本地 Chromium 时可加 `--browser` 指定程序路径。使用 `--query lang=en` 可以从英文入口再试一次。

```sh
python3 scripts/check_sections.py course/index.html plan.json --widths 320,1180
```

只使用可信的本地解压网页。工具会执行页面脚本，每种宽度使用独立的无痕上下文，断开网络，并阻止服务工作线程。返回 0 表示列出的项目通过，1 表示出错。未安装 Playwright 时仍能查看 `--help`。

## 让清单能发现真实故障

- `nav` 指向包含锚点链接的容器。窄屏改用原生下拉框时加 `"menu":"#courseSelect"`，每项 value 为目标 ID。吸顶栏用 `"sticky":"#courseBar"`。实际点击或选择后，检查地址片段、目标位置、可见内容和页面横向越界。探针 `probe` 在该板块内查找第一个匹配对象。加 `interactive` 时只试探控件能否接收点击，不真正触发播放或下载。
- `seed` 在导航前执行一次。只有 selector 时点击，加 fill 输入文字，加 choose 按值选择。别把播放当成普通准备动作。视频、语音应在本次路径保持安静。工具记录媒体播放调用、playing 事件和浏览器朗读调用，即便浏览器拒绝播放也能发现误触。
- `watch` 可同时核对多个值。默认读取输入值，`attr` 也可以是 `aria-pressed`、`data-cue` 或 `text`。通过 expected 证明准备动作生效。建议同时观察学习步骤、改过的实验输入和一道题的选择，避免总分不变却答错了另一道题。不要把翻译后必变的文案当成状态。
- 提供 `"switch":"#lang"` 时，检查 html 的语言属性确实改变，换语言后反向走完整份清单。语言切换需保留的状态沿用原始观察值。界面有延迟更新时按实测调节 `settle_ms`，默认 100 毫秒。
- `assets.selector` 只选本地下载链接。检查链接确实出现、文件未越出目录、内容非空，拒绝伪装成资料的 HTML 回退页。检查 JSON 解析以及 PDF、MP4、VTT 文件头。两种语言共用的必备文件列入 required，另可用 `assets.sha256` 写入已知正确的相对路径和摘要映射。翻译版用不同文件名时，再分别核实内容所属语言。
- 交付前在临时副本把资料链接指到不存在的文件，把换区事件改成清空输入或误播音频，确认测试分别拒绝。再以原文件复测。还要另测算法正确性、材料内容、真实媒体解码、实验带回和错题回看。此脚本不证明学生已掌握算法，也不验证联网编程运行环境。
