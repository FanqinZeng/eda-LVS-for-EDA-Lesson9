# 编码后，指针和旁白还在讲同一步吗？

要查三件事。每句是否按时响起，画面是否指向该句的对象，转折处是否仍停在上一步。把问题落到一句话、一个帧号和一个具体对象。最后用教材或手算例核对讲解本身。

## 先试一次可复现的错误

在视频专项目录运行。准备 Python 3、NumPy 和可执行的 FFmpeg，也可使用已安装的 imageio-ffmpeg。样例需要 libx264 和 AAC 编码器，检查需要 showinfo、select、aresample 和 -fps_mode。脚本只读取本地文件。生成样例时指定一个尚不存在的目录。

```sh
python3 scripts/make_render_tests.py route-test --check
```

[样例脚本](../scripts/make_render_tests.py)生成 15 个四秒短片，用噪声脉冲模拟四句的时序，不含真实讲解。自测逐一核对预期，包括报错的步骤。单独运行下面两行，看向北转弯时的区别。

```sh
python3 scripts/check_render.py route-test/timeline.json route-test/late_turn.mp4 --images route-test/frames
python3 scripts/check_render.py route-test/timeline.json route-test/late_turn.mp4 --images route-test/frames --probes route-test/probes.json --json
```

第一行应得 `PASS`。每秒 20 帧的例子中，向北走从第 40 帧开始，第 40–43 帧却仍在向东。四句的中帧都正确。第二行另查第 40 帧，预期报 `north / probe-mismatch@40`，退出码为 1。把片名换为 `lost_node.mp4`，小圆点消失也能检出。换为 `good.mp4` 应通过。选择左上角空白区域会漏掉这两种错误。

## 同一帧，两块区域

[打开对照练习](../assets/frame-check.html)。在第 120 帧，先只看左下角起点，猜白框里的像素是否合格。切到第二个检查项，比较转弯后亮点的位置。两次都能放大白框，切换语言保留各自的判断。

这个版本每秒 60 帧。第 120 帧是第 2 秒的起点，亮点本应到达上方，却还停在下方。第 121 帧已经正确。只查中帧或只看起点，都会漏掉这一次延迟。课堂演示时可以让学生再指一处能检出延迟的位置。

```sh
python3 scripts/check_render.py route-test/fast.json route-test/one_late.mp4 --images route-test/frames --probes route-test/many.json --inspect 120 compare.html --json > compare.json
```

这条命令预期返回 1。打开新生成的 `compare.html`，起点通过，目标失败。把影片换成 `precise.mp4`，给输出页换个新文件名，两处都应通过。每次都只需一份完整的检查清单。清单中 122 项加四个中帧共涉及 121 个不同帧号。

## 用于自己的课

1. 按[时间轴说明](timeline.md)保留每种语言实际使用的 `timeline.json` 和 `narration.wav`。母带为单声道 PCM16，采样率和长度与时间表相符。只比较同一录音经编码前后的版本。改写、重新录制、混音或变速后，先重新确认参考母带。
2. 从编码前的画稿留图，不能从待验 MP4 中截取参考。对每个 `cueId` 保存第 `(firstFrame + stopFrame) // 2` 帧。帧从零开始，包含起点，不含终点。例 `north.png`。ID 用可作文件名的唯一字符串，不含斜杠。目录有同名的网页截图与预览时先确认来源，再用 `--image-ext jpg` 等明确指定一种格式。
3. 按旁白挑选转折前后各一帧。瞬间切换取相邻两帧，渐显则取出现前与出现完毕后。把需要核对的区域写入额外的 JSON 列表。先在一个已知正常片段上量误差，再故意换成旧状态参考，确认这个区域能检出差别。

```json
[
  {"cueId":"north","frame":40,"reference":"frames/north.png",
   "region":[0.41,0.13,0.50,0.29],"maxMae":10}
]
```

`frame` 为整部影片中的帧号，须落在本句内。`reference` 为相对 JSON 的 PNG 或 JPEG 文件，须在该目录或子目录中。参考图和解码帧都等比缩放并居中补边到 320 × 180。可选 `region` 为补边后从左上角量的左、上、右、下边界，范围 0–1。省略即整幅。`maxMae` 可为这块区域单独指定平均 RGB 绝对误差上限，像素按 0–255 计。

如果旁白说出新数值，同时图中亮点移动，就给同一帧写两项。第一项框住亮点，第二项框住读数。用一次故意错开的参考验证两个框能各自报警。不要按帧号去掉第二项。工具会合并连续帧号、分层组合筛选条件，遇到很长的命令则边解码边筛选。即使没有抽查某帧的内容，仍核对它的显示时间。

可加 `--inspect 选中的帧号 新文件.html`，帧号必须在清单中。[导出工具](../scripts/frame_card.py)在新页面嵌入所选帧和它的各个参考图，可离线打开，不会覆盖已有页面。白框以外也会保留画面，分享前检查素材和文件名。放大显示的是执行核对时的 320 × 180 像素，细小文字请另看原片。

```sh
python3 scripts/check_render.py build-zh/timeline.json lesson.mp4 --images previews --probes probes.json --json > film-report.json
python3 scripts/check_render.py build-en/timeline.json en.mp3 --master audio/en.wav --audio-only --json > audio-report.json
```

[核验脚本](../scripts/check_render.py)默认在时间表旁找 `narration.wav`。`--audio-only` 只验声音，可用于网页预制音轨。`--ffmpeg` 可指定可执行文件。用项目自己的时间表时，顶层需有 `sampleRate, samples, fps, frameCount, cues`。每句需有 `cueId, startSample, speechSamples, stopSample, firstFrame, stopFrame`。每段语音后至下一段开始为显式停顿。帧边界按累计采样数换算并四舍五入。

## 如何读报告

先读全片的 `status` 和 `failures`。解码中断时不能据空列表判断合格。正常解码后，`requestedFrames` 是中帧和额外检查涉及的不同帧号数，`probeCount` 是额外检查项数。每句 `probes` 里的 `index` 是输入清单从 0 开始的序号。即便同一帧同一框重复出现，仍按各自的参考图、阈值和 `status` 判读。`mae` 显示四位小数，阈值比较使用未取整的数值。

| 结果 | 下一步 |
| --- | --- |
| `PASS` · 0 | 已通过所选范围。另看实际转折、读音、字词与章节定位 |
| `FAIL` · 1 | 查全局 `failures` 及出错句。核对错音、时间偏移、停顿有声、片尾截断或画面复用 |
| `ERROR` · 2 | 修复时间表、参考文件、参数或环境后重跑。参数格式错误时直接看终端提示 |
| `REVIEW` · 3 | 对照不足或疑似短时掉音。按 `startMs` 定位到句首并检查，记录复核结论 |

- **声音**　解码第一条音轨，按播放时间取每句实际波形。在原位置去均值后算相关性，默认 `--min-sim 0.90`。`possibleLagMs` 只帮助找原因，正值表示声音可能偏晚。整句均方根电平默认下限 `--min-db -55` dBFS，与母带的差值上限 `--max-gain-db 6` dB，总音长容差 `--tail-ms 60` 毫秒。显式停顿略过两端各 15 毫秒，余下至少 20 毫秒才检查，默认上限 `--max-pause-db -45` dBFS。用 20 毫秒窗每隔约 10 毫秒检查局部衰减，母带高于 −40 dBFS 而成片下降超过 18 dB 时提示复听。`dipFromCueStartMs` 从句首算起。安静的字尾、短脉冲与停顿边缘仍可能漏检。
- **提问后的留白**　整段波形相似度可能很高，下一句仍可能提早响起。用 `recordedParts` 生成的时间表会逐个检查标出的行内停顿，`holdDBFS` 按前一句 ID 记录电平。遇到 `unexpected-sound-in-pause@ask`，试听提问录音结束到下一句开始之间。可在测试副本里将答案开头提前混入一次，验证检查确实能发现。
- **画面**　核对首条视频流所有帧的显示时间与帧数。画面内容只检查中帧和指定帧。默认 `--max-mae 5`。每张中帧再和其他句的参考图比较，`gap` 是最接近的其他参考误差减去当前误差。比其他图明显更差时判错。两者相差不超过 `--min-gap 0.75`、重复静帧或只有一句时需复核。额外区域直接按其误差上限判断。
- **范围**　默认值是起点。换编码设置、画幅或字体后重做正反对照，记录调整依据。适合短课、整数恒定帧率和单一旁白。未验证多音轨选择、字幕语义、设备扬声器、改图后的浏览器朗读及学生是否学会。
