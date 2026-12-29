# “查看推导”应该打开哪一行？

沿用[布线手算表](evidence.md)。问每个通道现在溢出几条，以及哪些通道的合格判定相对上一步翻转。先填对整张表，再只改一处。每次都按提交键，不能只把答案传给判分函数。

| 对照 → 当前 | 正确填法 | 只改一处 | 查看推导时应看到 |
| --- | --- | --- | --- |
| 起点 → 交换 c、e | E 填 1，W 填 0，选“没有” | 改选 W | W 多选。两次都是 2 条网占 2 条轨道，网络从 d、e 换成 c、d |
| 交换后 → b 移到 W | E 填 0，W 填 1，选 E、W | 只选 W | E 漏选。网数从 3 降为 2，恰好合格 |
| 同上 | 同上 | W 填 0 | W 计数错。b、c、d 需要 3 条轨道，容量为 2，溢出 1 条 |

再同时漏选 E 且把 W 填 0。分别打开两条推导，切换语言并颠倒行序再试。检查对应的 `details` 已展开，键盘焦点在可见的 `summary` 上，行内有该对象的两次计算。全部答对可以浏览任意计算行，不能标出错项。把正确的 0 删成空白，或既没勾选也没明确选“没有”时不判分、不展示答案。

## 接入网页

在专项目录运行 `node scripts/check_review.mjs`，用 Node.js 18 及以上版本检查[手算断言](../scripts/check_review.mjs)。[判分与定位模块](../scripts/review.mjs)依赖同目录的 [evidence.mjs](../scripts/evidence.mjs)。下面的代码接到你自己的表单。离线单文件可在构建时合并这些模块。

- 使用 `<input type="number" min="0" step="1">`，两个字段分别命名为 `overflow-E`、`overflow-W`。复选框同名 `changed`，值分别是 E、W。另设互斥的“没有”框 `none`。未填时 `valueAsNumber` 返回 NaN，数字 0 是有效答案。
- `readPair()` 从当前题目读取已保存的对照和刚重算的快照，均沿用手算表的结构。`draw(report)` 更新固定容器 `panel` 内的反馈。传入 null 清空反馈，传入 `{graded:false}` 提示补全。仅在已判分时用 `saved` 和 `current` 画逐行推导。
- 每行用 `<details data-key="W"><summary>西侧 W</summary>…</details>`。按 `issues` 逐项解释计数错误、漏选或多选，提供对应的 `<button type="button" data-review="W">查看推导</button>`。同一对象有两种错误时可以共用一行。汇总题要给出汇总计算行，避免把总数错误归因于某个没有证据支持的对象。

```js
import {compareEvidence} from './scripts/evidence.mjs'
import {gradeReview, focusEvidence} from './scripts/review.mjs'

function bindReview(form, panel, readPair, draw) {
  let report = null
  function clear() {
    report = null
    draw(null)
  }
  form.addEventListener('input', clear)
  form.addEventListener('submit', event => {
    event.preventDefault()
    const {saved, current} = readPair()
    const counts = ['E','W'].map(id => ({
      id, expected:current.rows[id].evidence.overflow,
      actual:form.elements.namedItem('overflow-' + id).valueAsNumber
    }))
    const checked = new FormData(form).getAll('changed')
    const selected = form.elements.none.checked
      ? (checked.length ? null : []) : (checked.length ? checked : null)
    const {changedVerdict} = compareEvidence(saved, current)
    const grade = gradeReview(counts, changedVerdict, selected)
    report = grade.graded ? {...grade, saved, current} : grade
    draw(report)
  })
  panel.addEventListener('click', event => {
    const id = event.target.closest('button[data-review]')?.dataset.review
    if (id && report?.issues?.some(item => item.id === id)) focusEvidence(panel, id)
  })
  return {clear, redraw:() => draw(report)}
}
```

只绑定一次。改走线、换对照或重试时调用 `form.reset()` 和返回的 `clear()`。切语言时按 ID 保留表单值，调用 `redraw()` 重画原报告。按钮每次都从新画出的行中找同一 ID。若文字提示正确却跳错行，先查点击回调是否保存了初次绘制时的空表、旧行号或旧节点。
