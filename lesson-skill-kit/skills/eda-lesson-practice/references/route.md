# 插入一道题后，正在回答哪一题

当学生的输入决定后续题目时，先手写一对路线。至少让一道题改变位置。记录当前输入、题目 ID、该题选项、每题最近一次提交结果。菜单、讲稿和评分都从同一次计算生成。跳到另一个题目时取消旧朗读和延迟反馈，切语言按题意和选项含义恢复。

## 两分钟试讲

打开[二选一数据选择器](../assets/mux.html)。这是无声练习。S 为 0 时输出 D0，S 为 1 时输出 D1。D0 和 D1 的初值分别为 0 和 1。

| 操作 | 独立推断 | 应当看见 |
| --- | --- | --- |
| 首题选 D0，下一题选 0 | S = 0，走 D0 | 2 / 2，当前为输出题 |
| 把 S 改成 1 | 当前实际输出应为 1 | 0 / 3。原来的输出题移至第三位，仍是当前题。原解析消失 |
| 打开第二题，心里翻转 S，选 1 | 假设 S = 0，输出应为 0 | 0 / 3，第二题带重试标记，实接 S 仍为 1 |
| 切换英文，重答后选 0 | 同一假设 | 重答时先收起旧解析，提交后为 1 / 3 |
| 在第二题直接把 D0 改成 1，再选 1 | 即使翻转 S，两路现在都为 1 | 先变为 0 / 3，再变为 1 / 3 |
| 连按两次撤销改值 | 第一次只恢复 D0，第二次再恢复 S | 先恢复第二题及其选项 0，再恢复两题原例和 2 / 2，保持英文 |

本例按最近一次提交计分，重答与跳过保留最近成绩。改值后即使手动拨回原数值，也算新尝试。撤销才回到历史作答。若采用首答或最佳成绩，另写预期。当前题被删除时，先约定回到哪一个仍存在的步骤，并向学生说明。

## 换成自己的课程

在本专项目录运行 `python3 scripts/check_route.py`，需 Playwright 同步接口、支持可访问树快照的 Chromium，也可用 `--browser "/path/to/browser"` 指定本机浏览器。它在 320 和 1024 像素宽度分别核对 18 个状态，还会故意传入六份错误记录。

在自己的 Playwright 测试中导入[检查函数](../scripts/check_route.py)。下面的页面数据取自示例第二题答对后按「重答」的时刻。先执行上表前四行，再点 Retry。菜单保留一个勾，当前却没有已选项。

```python
from scripts.check_route import check_route

rows = page.locator('#menu button').evaluate_all(
    'nodes => nodes.map(n => [n.dataset.key, n.innerText])')
active = page.locator('#menu [aria-current=true]')
pick = page.locator('#options [aria-pressed=true]')
check_route(page.inner_text('#score'), rows,
    ids=['wire','flip','value'], marks={'flip': True},
    current=active.get_attribute('data-key'), expected='flip',
    choice=pick.get_attribute('data-key') if pick.count() else None,
    selected=None)
```

- `summary` 是可见的「答对数 / 总题数」。`rows` 逐行保留页面顺序和重复 ID，每行给出 ID 和含 ✓ 或 ↻ 的文字。未答行没有标记。不同符号需先转换。不要在检查前将实际行转成字典，否则同名题可能被覆盖。
- `ids`、`marks`、`expected`、`selected` 来自独立手算。只给已提交题填布尔值，选项使用稳定的字符串标识。若各语言的题序不同，分别列出预期顺序。
- 把勾从第二题挪到第一题，总分不变，仍应报告 `score` 偏差。把第二题移到末尾，应报告 `order` 偏差。

这项比较只核对以上记录。要查讲稿或语音，另用[分通道检查](reveal.md)。从题目刚出现、还没读完时就检查，随后再测暂停、重答和改值。改值后故意触发旧请求迟到的结束回调，确认它不能恢复旧解析。
