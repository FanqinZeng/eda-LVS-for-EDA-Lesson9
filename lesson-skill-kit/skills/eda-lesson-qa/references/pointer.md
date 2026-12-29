# 验证拖动是否跟手

把事件送达、拖动预览、松手提交和主动取消分开核对。先从新页面的第一次触摸开始，分别向横、竖、斜方向拖，再反向经过旧坐标。至少换一次起点或首段距离。最后从空白处滑动，确认页面仍能滚动，模型不变。一个方向通过不能代表其他方向。

## 接入自己的测试

在本专项目录导入[手势检查函数](../scripts/check_pointer.py)。使用同步 Python Playwright 和单独的前台测试页。鼠标用 Playwright 自身接口。触控用 Chromium 系浏览器创建 `has_touch=True` 的页面，需要 CDP。下例假设滑块只沿水平方向移动，每格 20 个 CSS 像素，从第 2 格出发，松手就近落格。请替换自己的选择器、读数方法与独立手算值。

```python
from scripts.check_pointer import probe_drag

def center():
    b = page.locator("#knob").bounding_box()
    return b["x"] + b["width"]/2, b["y"] + b["height"]/2

args = dict(point=center, state=lambda: page.inner_text("#cell"),
            offsets=[(26, 2), (50, 3), (50, 3), (26, 2), (57, 1)],
            project=lambda dx, dy: (dx, 0), touch=True)
print(probe_drag(page, expected="5", **args))
# 在原页面上另做一次手势，取消时应仍在第 5 格。
print(probe_drag(page, cancel=True, **args))
```

- `point()` 每次从实际画面读同一对象的稳定锚点。若按下点偏离锚点，用 `grab=(偏移横量, 偏移纵量)`。所有坐标使用主页面视口的 CSS 像素。先滚到可见位置，路径留在视口内。
- `offsets` 是相对按下点的累计位移。连续相同的坐标按停留再检查一帧。反向回到同一坐标时，要求同一指针产生更新的事件序号。默认跟随两轴。单轴、边界夹取或拖动中已吸附时，用独立的 `project(dx, dy)` 算出对象应移动的距离。
- `state()` 读取释放后的稳定值，可以包含坐标、对象身份与当前评分。提交时对照 `expected`，主动取消时自动对照按下前的值。另试撤销一次，整段移动应只占一次撤销。异步求解时在读取函数内等指定版本完成。

## 怎样解释结果

| 现象 | 下一步 |
| --- | --- |
| `queued` 大于零 | 注入命令返回后的首次查询还没看到目标事件。函数会等待实际派发，不能据此推断画面落后。 |
| `delivery` 超时 | 检查起点、移动距离、被合并的事件和接收目标。默认等待 1000 毫秒，可调 `timeout_ms`。 |
| `interrupted` | 松手前收到意外结束。记录命中对象、指针编号、捕获目标、滚动位置与 `pointercancel`。比较只在编辑对象上处理触摸的临时页面，并复测空白区滚动。 |
| `geometry` 超差 | 对应事件已派发并经过一次动画帧回调。核对缩放、抓取偏移、滚动、轴限制与吸附时机。默认每轴误差不超过 1 CSS 像素，可调 `tolerance`。 |
| `drop` 或 `cancel` | 预览位置通过，但最终输入或作答状态与预期不同。检查提交和恢复逻辑。 |

报告 `moves`、停留次数 `holds`、`queued` 和最大单轴误差 `max_error_px`。用临时测试页人为偏移对象几像素，确保会报错。检查只覆盖单指逐点操作和可读的几何位置，连续高速输入、真机端到端延迟与显示帧率需另测。

## 触摸中断的最小对照

如果横拖通过，但竖拖时模型不动而页面滚动，先在新页面重现。确认按下时命中正确对象，随后收到浏览器发出的 `pointercancel`。在另一张临时测试页上只拦截从可拖动对象开始的可取消单指触摸。下例假设可编辑对象用 `data-edit` 标记。

```js
board.addEventListener('touchstart', event => {
  if (event.cancelable && event.touches.length === 1 &&
      event.target.closest('[data-edit]')) event.preventDefault()
}, { passive: false })
```

比较两页上同一条路径的指针事件、对象位置、滚动量和最终模型。再从空白位置滑动，要求滚页仍然可用且输入没变。若局部对照有效，再按项目的手势约定决定修复方式。手势监听可能影响原生点击，复测轻触、键盘操作及多指行为。不要用整页禁止滚动掩盖冲突。即使起点看起来一致，也记录实际按下坐标，尤其注意 SVG 描边和缩放带来的小数差别。
