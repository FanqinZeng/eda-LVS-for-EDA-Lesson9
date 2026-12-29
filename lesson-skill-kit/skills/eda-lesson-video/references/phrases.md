# 让两种配音讲到同一个动作

一个镜头先问“来得及吗”，再描路径、算延迟、给出裕量。中文开头短，英文开头长。若直接按镜头百分比换音轨，箭头可能已经走到一半，英文却还在提问。若外挂字幕从开头显示整段，学生还会提前看到答案。

## 先试一遍

在视频专项目录运行。使用 Python 3 标准库。指定两个尚不存在的目录。

```sh
python3 -B scripts/check_phrases.py --example try-timing
python3 -B scripts/phrase_map.py try-timing/first.json try-timing/second.json try-timing/cuts.json try-aligned --fps 24
```

[短例](../scripts/check_phrases.py)用假设的时间表演示操作，不附录音。组合路径只计两段门延迟，预算 8 ns。沿路径从 10 到 18 描箭头后，先算出 3 + 6 = 9 ns，再给出裕量 8 − 9 = −1 ns。第一轨第 3.000 秒，箭头在 14。切到第二轨应在第 4.575 秒，箭头仍在 14。分别打开两份 VTT，检查“负一”从 5.600 秒、“−1”从 5.500 秒才出现。

## 逐句录音时直接读 WAV

先运行[重录示例](../scripts/check_recordings.py)。测试用 PCM 脉冲标出每条 WAV 的起点，不含旁白。第一种语言的提问延长 2100 个采样点，24 fps 时答案从第 47 帧移到第 53 帧。旧的第 47 帧现在还在移动搜索边界。另一种语言依然在第 63 帧揭晓。

```sh
python3 -B scripts/check_recordings.py --example try-search
python3 -B scripts/phrase_map.py try-search/zh/output/timeline.json try-search/en/output/timeline.json - try-search-map --fps 24
```

换成自己的两份[录音清单](timeline.md)，对齐同一段内两种语言的 `parts` 顺序和 ID。每轨单独运行 timeline.py，再将上面两份时间轴替换成自己的路径。`-` 表示没有手填切分点。若部分段落仍是整段录音，将 `-` 换成下面的 cuts.json，只为需要手动分句的段落填位置。脚本拒绝用旧切点覆盖逐句录音的实测位置。

## 整段录音时标注句首

1. 用[配音时间轴](timeline.md)分别生成两份 timeline.json。按相同的 `cueId` 配对，场景和事件一致。同一场景有不同句数时，可把相同含义的几句合在一段。若两版推导次序不同，先按可对齐的步骤重新分段。
2. 逐轨试听并核对波形，标出提问、动作、每次离散判断和答案的起点。优先在相邻语句间的静音处切分。连读处人工回听。保留原始音频版本，重录或裁剪后重测。字幕可保留数学符号，旁白读自然语言。
3. 在 cuts.json 只列需拆分的段落。每行 `id` 在这段内唯一，`offset` 是两轨相对各自段首的整数采样点。比如从段首算起，第一轨 8 kHz 的第 1 秒和第二轨 16 kHz 的第 3.1 秒都指箭头出发。分段文字按原样连接须等于各自时间轴的 `caption`，保留词间空格。

```json
{
  "timing": [
    {"id":"ask","offset":[0,0],"text":["能按时到达吗？","Can the signal arrive on time? "]},
    {"id":"move","offset":[8000,49600],"text":["走完两段。","Trace both edges. "]},
    {"id":"sum","offset":[24000,64800],"text":["延迟共 9 纳秒。","The delay totals 9 ns. "]},
    {"id":"slack","offset":[36800,72000],"text":["裕量为负一纳秒。","Slack is −1 ns."]}
  ]
}
```

4. 按上面的顺序把两份时间轴、cuts.json 和新目录交给[生成脚本](../scripts/phrase_map.py)。它输出 `first.vtt`、`second.vtt` 和 `phrases.json`。字幕边界向上取整到毫秒，避免提早出现。未拆分的段落仍整段显示。把各轨的新 VTT 与对应音频一起交付，保留原时间轴用于章节和整段检索。只在浏览器里换字幕无法改变成片中已经绘制好的文字。

加上 `--fps 24` 会另存 `frames.json`。两轨的字幕各有一张帧表，按实际帧率替换 24。从零计数，`firstFrame` 包含起点，`stopFrame` 不含终点。只在对应帧内绘制该行 `caption`。按时间轴的 `frameCount` 截止，片尾字幕取整多出的一帧无需补画。短例第一轨 5.600 秒揭晓，向最近帧取整得到第 134 帧，显示时间却是 5.583 秒。向上取整的第 135 帧在 5.625 秒，才可以显示答案。不要把首帧到末帧的插值比例直接当成媒体时钟。若字幕太短而分不到帧，重新安排停顿或合并同一含义的短句。

## 渲染帧与离散判断

在脚本目录导入 `phrase_map`。使用上一步导出的 `phrases.json` 作为 `table`。单语逐句录制时可直接用 `table = phrase_map.align(timeline, timeline)`，取第一轨。下面用从零开始的全片帧号 `n`，帧率 24，求解器已经确定搜索结果。

```python
view = phrase_map.at_pts(table, 0, n, 1, 24)
if view and view["cueId"] == "search":
    moving = view["id"] == "move"
    revealed = view["id"] in ("answer", None)
    # 右端标记平滑移动，答案只在 answer 开始后出现。尾部留白保留最后姿态。
    edge = 4 - 2*view["phase"] if moving else (2 if revealed else 4)
    caption = view["caption"][0]
```

复核成片时，将 `n, 1, 24` 换成该帧的整数显示时间戳和时间基的分子、分母，先对齐音视频起点。例如时基为 1/90000，传入 `pts, 1, 90000`。函数按绝对时间选择当前段和句子。时间不在任何段内时返回 `None`。不要把段内归一化进度当作帧号，也不要在分镜脚本里手填第二份句首时刻。

## 接入画面与讲稿

从 `phrases.json` 按 `cueId` 取 `parts`。两轨的 `start`、`speechEnd`、`stop` 都是从整条音轨起算的绝对采样点。后两项分别是录音结束和额外停顿结束。在脚本目录导入 `phrase_map` 后，可用以下语句检验播放器的跳转。`table` 是读出的 `phrases.json`。示例假设程序已有当前步骤 ID、当前轨号和音频位置（秒）。

```python
rate = table["rates"][track]
raw = seconds * rate
nearest = round(raw)
source = nearest if nearest / rate == seconds else raw
now = phrase_map.locate(table, cue_id, track, source)
target = 1 - track
offset = now["sample"][target]
seek_seconds = None if offset is None else offset / table["rates"][target]
```

- 轨号为 0 或 1。把实际播放秒数乘以本轨采样率，在左闭右开区间中取当前短句，逐句录音用该句的 `audioEnd` 作为动作终点，整段标注用下一句起点或 `speechEnd`。令 `phase = (当前位置 − 起点) / (终点 − 起点)`。目标采样点为目标起点加上 `phase` 乘目标区间长度，再除以目标采样率得到跳转秒数。
- 返回的 `id` 与 `phase` 决定动作姿态，`sample` 是两轨定位点。保留未取整的进度，换语言不提前提交离散判断。导出固定视频时，按每帧的显示时间读取对应音轨。若需防止答案过早出现，第一帧的显示时间不能早于揭晓点。`caption` 提供同一句双语字幕，`transcript` 仅含本段已经开始的文字。预测期间另行收起后续步骤的答案及旧反馈。回看时按当前位置重建。
- 逐句录音有行内停顿时，`audioEnd` 到下一行起点之间的 `holding` 为真，`phase` 固定为 1，字幕仍为上一句。切语言时映射到对应停顿内的相同比例，目标轨没有停顿则返回空定位点。
- 单独映射段尾停顿。此时 `id` 为空，字幕清空，保留完成姿态。目标轨缺少对应停顿时，定位点为 `None`，可保持当前帧等学生继续，避免误跳下一步。编辑后若示例或表述改变，重新求解、生成讲解，旧预录时间表随之失效。

## 浏览器切换预录旁白

把[播放时钟](../scripts/phrase_clock.mjs)和导出的 `phrases.json` 放进网页工程。模块只计算位置，不启动播放器。在视频专项目录运行 `node scripts/check_phrase_clock.mjs` 可先试[两条线段的例子](../scripts/check_phrase_clock.mjs)。只用 Node 内置模块，时间表是假设值。

```js
import {createPhraseClock} from './phrase_clock.mjs'
const at = createPhraseClock(table) // 用 phrases.json 的内容建一次索引
const view = at(track, audio.currentTime)
if (view) {
  const target = 1 - track
  const seconds = view.seconds[target]
  if (seconds !== null) nextAudio.currentTime = seconds
  // 目标轨没有对应留白时保持原姿态，等用户继续，避免直接播出答案。
}
```

- 轨号 0、1 可以使用不同采样率。传入从整条录音起算的秒数。段与段之间的空隙和片尾之后返回 `null`。区间包含起点、不含终点。持有交互状态的播放器自行保存暂停或播放意图，切换前停止旧音轨并让旧回调失效。
- 用 `cueId`、`id`、`phase` 绘图，显示对应语言的 `caption[target]`、`transcript[target]`。句中留白时 `holding` 为真，保持当前句末。段尾 `tail` 为真，`id` 为空，清空字幕并保留最后姿态，此时 `phase` 表示尾部停顿已走过的比例。缺少目标停顿时 `seconds[target]` 返回 `null`。检查空值时注意第 0 秒是有效位置。重新录音后重建索引，改题后按新的事件讲解。
### 第一次重绘仍可能回到上一句

线段覆盖区间为 `[0, 3)` 和 `[3, 5)`。学生判断两条线会不会同时占用一个位置。提问后，第一轨从采样 98,923 才说出“一条”。用 `54813/44100 + 44110/44100` 对应的秒数起播，首帧仍在等待。先在采样单位相加，再用 `98923/44100` 起播，首帧才是答案。比较时把每个边界直接除以本轨采样率，避免先将秒数乘回采样率后落入上一句。

即便请求时间正确，浏览器在 `seeked` 后读回的时间也可能稍早。将写入的秒数保存在本次播放请求中。在本次定位完成、确认仍是同一音轨和同一请求后，正向播放时可用 `at(target, nextAudio.currentTime, seconds)` 绘图。第三个参数只给本次播放的时钟设下限。它不会改写音频或把所有时刻加上一个偏移量。用户真正停在前一瞬间，仍能看到提问。

- 新定位、手动前跳或回退、换轨及编辑都要废弃旧下限和旧回调。定位到 0 秒时保存 0，不沿用上次的值。暂停时可保留当前画面。新播放请求若没有主动设定起点，省略第三个参数。
- 若旧轨仍有异步事件，先核对请求身份再读时钟。定位尚未完成时保留已选的语句，避免把回退前更晚的时刻画出来。下限无法识别过期回调，也无法修正音轨本身的偏移。
- 在句首、留白开始处及前后各一个采样点切换。分别观察点击时和新音轨开始播放后的第一帧。时间误差极小也可能换了一行。定点测试可注入音频时钟，另用真实音轨检查浏览器的定位和解码。

## 怎样检出假通过

先展开讲稿并打开双语字幕，再在每个转折前、当中、之后双向切换。拍下箭头、数值或实际引脚位置，检查新音频起播点和下一条判断。把随片 VTT 单独挂载到播放器，读取实际激活的字幕。再换回整段 VTT 作对照，确认能检出提前显示的答案。检查末句时分开看标注的尾停顿和实际静音，时间偏差本身不能证明漏听。

脚本能查时间顺序、段落身份和文字拼接，无法自行验证译文含义、动画动作或真实发音。若切分错在词中或字幕与回答同组，仍需人工移点、拆句并复听。
