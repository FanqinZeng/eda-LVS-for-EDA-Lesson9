# 进度条回到同一格，题目还在吗

打开[无声练习](../assets/scrub.html)。从 S 到 T，直达要 7，经过 A 要 2 + 4 = 6。先选「经过 A」。进度条每格一秒，暂停题在 5.80 秒，推导从 6.00 秒开始。两者都显示刻度 6。

1. 把滑块从 6 拖到 2，保持按下再拖回 6。此时试看的是 6.00 秒的推导。
2. 松手。查看时间、问题、所选路线和判分。应该回到 5.80 秒，原来的答案仍选中。点播放才进入推导。
3. 查看下方事件记录。滑块途中发出多次 `input`，回到原刻度松手时，浏览器可能一次 `change` 也不发。此时若只等 `change`，试看画面就可能一直留着。换成另一个刻度松手再对照。

## 给自己的播放器设对照

先约定产品语义。下表适用于按下后暂时停播、拖动时试看、换位置松手才提交的播放器。连续提交的编辑器、直播或只能跳章的进度条需要另定预期。

| 按下前 | 手势 | 松手后一起查 |
| --- | --- | --- |
| 已选答案，停在一道题 | 拖离后回原格 | 原步骤、精确时间、题目、选项、解析、图形与累计得分保持一致 |
| 正在播放 | 拖离后回原格 | 继续同一处，只有一个有效播放任务。迟到的旧结束或错误回调不能跳步 |
| 暂停在普通步骤 | 拖离后回原格 | 仍暂停。再按右方向键，不得突然出声 |
| 正在播放 | 松手换位 | 按新位置续播一次，字幕、步骤和讲解同属新位置 |
| 正在播放 | 拖到末端 | 若课程约定停在末帧，不能意外从开头重播 |
| 任一状态 | 手势取消 | 按事先约定恢复，不能留下未完成的拖动状态 |

有学生修改过的路线时，两条路线各做一次。检查录音播放位置和合成朗读起句时分别记录实际能力。系统语音只能从句首接读时，确认仍在同一条依据，并保留画面的操作进度。

制作时可把按下时的精确位置、题目与播放意图存成快照。用手指编号区分当前手势，在 `pointerup`、`pointercancel` 或页面另行规定的结束路径上收尾。释放可能发生在控件外。后到的 `change` 不得重复启动。同刻度返回直接取快照，用刻度乘时长可能已经跨题。键盘定位应单独测试。

## 用浏览器复验

按[自动复验环境](resume.md#自动复验)准备 Python Playwright 和 Chromium。在本专项根目录运行，已有浏览器时可加 `--browser /path/to/chromium`。

```sh
python3 -B scripts/check_scrub.py
```

[脚本](../scripts/check_scrub.py)用浏览器原生进度条和实际鼠标事件、模拟触控事件。只控制示例的动画时钟。标准路径有桌面和窄屏各五种，另加触摸取消。八种内存故障副本分别漏收尾、按刻度还原时间、丢选项、忘记续播、暂停时误播、重复启动、末端重播、接受旧回调。正常路径通过且故障被识别后才输出 PASS。此例不测扬声器听感。

### 接入别的页面

把 scripts 放进 Python 导入路径。每次页面加载后调用一次 `watch(page, 选择器)`。下例用于已经答过题、停在同一页的播放器。按实际界面替换选择器和取值方法，`drag_back` 由测试方按控件尺寸实现。

```python
from check_scrub import Frame, watch, events, verify

def read():
    return Frame(
        tick=float(page.input_value('#seek')),
        step=page.get_attribute('#lesson', 'data-step'),
        playing=page.get_attribute('#play', 'aria-pressed') == 'true',
        evidence=page.evaluate("""()=>[
            document.querySelector('#time').textContent,
            document.querySelector('#caption').textContent,
            document.querySelector('#answers [aria-pressed=true]')?.id,
            document.querySelector('#reason').textContent,
            document.querySelector('#score').textContent
        ]"""))

watch(page, '#seek')
before = read()
drag_back(page)
released = read()
trace = events(page)
verify(before, trace, released, no_change=True)
```

- `events` 取走本次记录。手势必须确实离开过起点，并回到原数值。窄屏上一像素可能跨好几格。以最后一次原生 `input` 为准，松手后播放器可能已改写控件的值。不要用脚本赋值并派发事件替代真实手势。
- `no_change=True` 专门确认浏览器没有发 `change` 的情形。若本机浏览器发了该事件，去掉此参数可检查功能，仍需把未复现的情形单列。轨迹不完整或没有拖到指定刻度时会得到 `ValueError`，不足以评判播放器。观测结果与期望不符时为 `AssertionError`。
- 换位时传入独立算出的 `target=Frame(...)`。不要把实测终态原样传回。取消手势并约定恢复时用 `canceled=True`。检查迟到事件时，先保存松手结果，再触发旧回调，传入 `late=read()`。比较精确时间要控制播放时钟，或记录同一媒体事件对应的时间，避免把正常推进误判为跳步。
- 如果一次恢复会开启一次新播放，可在 `Frame.starts` 记录累计启动次数。脚本要求继续播放时恰好增加一次，停住时没有增加。复用原任务的播放器可省略该字段，自行核对活跃任务与后续进度。脚本自带的 `move` 只针对示例的水平、从左到右、0 至 12 刻度，换页时应按真实控件测量。
