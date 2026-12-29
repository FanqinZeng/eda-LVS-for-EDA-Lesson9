# 什么时候可以读到答案

先把每个教学步骤标为待答、已答或例题，再约定允许出现的证据。学生能用规则自己算出答案，说明信息足够。直接把这次的结果写入提问、目录、字幕或按钮名称，才会绕过预测。若要求跟随语音逐句揭示例题，另做时间对齐检查。

| 阶段 | 应当出现 | 需要阻止 |
| --- | --- | --- |
| `question` 待答 | 当前输入、规则、问题和可选项 | 本次结论、正确选项标记、旧解析 |
| `answered` 已答 | 本次判断、反馈及能复算的推导 | 旧输入的结论或反馈 |
| `worked` 例题 | 允许提前阅读整段，按课件约定检查推导 | 冒充学生作答、使用过期结果 |

重答或改输入后重新判断阶段。课件若先带学生读例题，再出同一道题，记录为复习。要考独立预测，先换一个会改变答案的输入。

## 两分钟试做

打开[一位全加器](../assets/carry.html)。保持双语字幕开启、讲稿展开。手算三个输入之和等于两倍输出进位加本位结果。

1. 初始输入为 1、0、1。只读到「先数三个输入」及 “Count the ones”。选 Cout = 0，检查给出纠错和 `2 = 2 × 1 + 0`。点「再猜一次」，结果和选择应消失。
2. 切至 English，点 “Show worked example”。讲稿可以立即显示整式，两个选项都不应选中。
3. 把 Cin 切到 0，重新预测。选 Cout = 0，检查 “Correct.”、中文「输出进位为 0」与 `1 = 2 × 0 + 1`。此时把 B 改为 1，看主字幕与译文是否一起收回答案。再选 Cout = 1。
4. 收起讲稿、关掉译文，重答后逐一打开。滚动查看屏幕下方的内容，再用键盘和读屏检查按钮名称、提示和选择状态。

## 在自己的浏览器测试中复用

在本专项目录用带 Playwright 的 Python 和 Chromium 运行 `python3 scripts/check_reveal.py`。已有本机浏览器可追加 `--browser "/path/to/browser"`。需要支持 `aria_snapshot` 的 Playwright 和支持 `checkVisibility` 的浏览器。脚本离线打开样例，在 320 和 960 像素下分别检查正常路径和八处故障，包括一处只藏在无障碍名称中的答案。

以下代码使用 Playwright 同步接口。让 `page` 停在示例首题，按动作序列独立给出预期步骤号。从页面读取实际步骤号。移植时更换选择器、步骤号和两种语言的句段，补上目录、图例等可能提前显示答案的位置。

```python
from scripts.check_reveal import capture, verify

channels = {"main": "#caption", "cc": "#translation", "notes": "#script",
            "ask": "#ask", "choices": "#choices", "result": "#feedback"}
seen = capture(page, page.locator("main").get_attribute("data-step"), channels)
verify(seen, expected_step="carry-0", phase="question",
       need={"main": ["三个输入"], "cc": ["Count the ones"],
             "notes": ["A + B + Cin"], "ask": ["送往高位"]},
       answers=["输出进位为", "Carry out is", "高位收到", "The next bit receives"])
```

- 每个选择器应指向一个稳定的 HTML 容器。隐藏内容留在 DOM 中很常见，检查可见文字与可访问树，保留可滚动到的内容。再点开可展开区域重测。不要把整个页面的 `textContent` 当成学生能读到的内容。
- `need` 逐通道要求可见证据，防止空白页蒙混过关。用独立手算的结果验证已答或例题。用 `stale` 列出本步不可能成立的旧句。若新旧结果碰巧相同，检查改变的操作数或推导过程。避免把两个选项都可能出现的数字当作泄题。
- 每次只改一处。故意在译文中加上 “Carry out is 1.”，核对异常含 `carry-0` 和 `cc/text early`。恢复后再试另一个通道。对语音课件，把本观察区间新发出的朗读请求列表传给 `capture(..., spoken=requests)`。在改动后补发旧回调，重新采样。请求文本只能证明送交了哪些字，需另听实际播放。
- 脚本忽略空白，按字面片段匹配。它读取可见文本、可访问树及部分提示属性，无法判断同义改写、颜色、画布、遮挡、真实读屏体验或两次采样间的闪现。需另看关键帧并检查交互状态。
