# 配音、动画和字幕共用时间轴

适用于短课。准备单声道、同采样率、16 位线性 PCM WAV。每段旁白一个文件。使用同一目录或其子目录中的 WAV，按实际播放顺序在 `cues.json` 里列出片段。

```json
{
  "cues": [
    {"cueId":"predict-1","sceneId":"predict","chapter":"先预测","eventIds":["gap/A-B"],"wav":"ask.wav","caption":"把 B 右移两格，违规总数会变吗？","pauseMs":1200},
    {"cueId":"compare-1","sceneId":"compare","eventIds":["gap/B-D"],"wav":"answer.wav","caption":"左侧达标了，右侧只剩一格。"}
  ]
}
```

在视频 Skill 目录下运行，使用 Python 3 标准库。输入文件的相对音频路径以 JSON 所在目录为准，输出目录使用尚未占用的路径。

```sh
python3 scripts/timeline.py cues.json build-zh --fps 24
```

- `narration.wav` 按顺序合并原始语音及明确指定的尾部停顿。用采样点数判断音频时长。
- `captions.vtt` 显示每个语音段的台词，不覆盖额外的预测停顿。长句先拆成独立语义片段。若片段自身含有静音，字幕覆盖该段静音。
- `timeline.json` 含章节起点、音频采样位置、每个片段的帧范围和总帧数。`firstFrame` 包含起点，`stopFrame` 不含终点。逐帧读取对应事件绘图。使用累计采样位置统一取整，总长度误差至多半帧。
- `cueId` 每次出现都要唯一。同一镜头内可以有多个语音片段，用相同 `sceneId`。两种语言独立编排，再按语义场景映射。共同使用一套视频帧时还需对齐每个场景的时长。

## 一个镜头有多条独立录音

在同一 `cues` 列表中，按需要把某段的 `wav` 与 `caption` 换成 `parts`。下例在有序数组 2、5、5、9 中找第一个 5，从零开始编号，搜索区间右端不包含在内。

```json
{"cueId":"search","sceneId":"bisect","parts":[
  {"id":"ask","wav":"ask.wav","caption":"下标 2 命中，就停吗？","pauseMs":333},
  {"id":"move","wav":"move.wav","caption":"继续找左边，右边界移到 2。"},
  {"id":"answer","wav":"answer.wav","caption":"左边只剩 2 和 5，第一个 5 的下标为 1。"}
],"pauseMs":220}
```

- `id` 是当前段内唯一的语义动作名。每条录音一行字幕，英文保留句间空格。程序按实际写入的 WAV 长度生成 `recordedParts`，每行的 `offset` 相对本段起点，`speechSamples` 是这条 WAV 的采样数。
- 行内 `pauseMs` 在下一句前插入静音，保留该句字幕和已经完成的姿态。最后一句后的留白用外层 `pauseMs`，此时字幕清空。段级 `speechSamples` 包含中间的留白，排除尾部留白。WAV 自带的静音无法据此自动识别。
- 只要清单用到 `parts`，全轨 WebVTT 就按各句起止采样点向上取整到毫秒。段级帧号仍按最近帧分配生成工作量。动画按[实际显示时刻](phrases.md)选句并提交判定。重录或裁剪后重跑时间轴，更新变动镜头和后续定位，避免在分镜中另抄一套比例。

## 合成与复验

完成逐帧绘制后，可用以下命令合成常见的网页播放格式。下面假定 `frames/000000.png` 开始的连续图片已按上面的 24 fps 时间轴生成，字幕作为独立 WebVTT 交给网页。需要独立成片也能看见字幕时，在绘图阶段加入字幕或另做字幕封装。

```sh
ffmpeg -n -framerate 24 -start_number 0 -i frames/%06d.png -i build-zh/narration.wav -c:v libx264 -pix_fmt yuv420p -c:a aac -movflags +faststart lesson.mp4
```

该脚本只做时间编排，不合成语音、绘图或自动生成 MP4。它会拒绝完全静音、规格不一致、重复编号和会覆盖已有输出的输入。仍需试听音量、读音和停顿，检查画面中的文字宽度。

渲染期间为每句保存一张以 `cueId` 命名的中帧，另存算法转折前后的关键帧。编码后用[成片核验说明](render.md)将作品与这些参考图和母带对照。
