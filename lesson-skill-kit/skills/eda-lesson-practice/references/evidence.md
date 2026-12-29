# 溢出量相同，布线变在哪里？

先给学生看两个通道及各自承载的网络。每条网只走一个通道，占一条轨道。东侧 E 和西侧 W 的容量都是 2。每个通道的溢出量为 `max(0, 占用 − 容量)`，等于容量算合格。这里已经给出走线，不要求学生搜索路径。

每次操作后，先问“哪几个通道的合格判定变了”，再问“哪几个通道的判定没变，但占用它的网络换了”。两题都允许明确选“没有”。作答前只给输入，核对后才显示末两列。

| 步骤 | E 上的网 | W 上的网 | E、W 溢出量 | 和上一步比较 |
| --- | --- | --- | --- | --- |
| 起点 | a、b、c | d、e | 1、0 | E 超出一条 |
| 交换 c 和 e | a、b、e | c、d | 1、0 | 两边判定都没变，两边涉及的网络都变了 |
| 再把 b 移到 W | a、e | b、c、d | 0、1 | E 恢复合格，W 开始溢出 |

若学生最后只选 W，追问 E 原先多用的那条轨道现在怎样了。再让学生从起点自行构造另一组总溢出为 1 的方案，先写明应与哪一步比较。只要满足题目条件就接受，不要求照抄示范路线。

## 接入自己的页面

在本专项目录用 Node.js 18 或更高版本运行[手算对照](../scripts/check_evidence.mjs)。不需要安装依赖。

```sh
node scripts/check_evidence.mjs
```

[通用模块](../scripts/evidence.mjs)也可以在网页的 ES 模块中导入。要双击离线打开的单文件网页，在构建时把源码并入同一个模块。以下用自测中的 `routingRows` 生成各行，迁移时替换成自己的求解器。

```js
import {snapshot, compareEvidence, gradeSet} from './scripts/evidence.mjs'

// 两个按钮的处理函数。调用时传入当下的走线。
let saved
function saveReference(routes) {
  saved = snapshot(routes, routingRows(routes))
}

function checkAnswers(routes, answers) {
  if (!saved) return {status:'need-reference'}
  if (answers.verdict == null || answers.evidence == null) return {status:'incomplete'}
  const current = snapshot(routes, routingRows(routes))
  const changes = compareEvidence(saved, current)
  return {
    status:'graded', saved, current,
    first:gradeSet(changes.changedVerdict, answers.verdict),
    second:gradeSet(changes.evidenceOnly, answers.evidence)
  }
}
```

- 输入用对象 ID 或参数名作键。每行提供 `{id, verdict, evidence}`。例如 `{id:'E', verdict:'overflow', evidence:{capacity:2, nets:['a','b','e'], overflow:1}}`。按行 ID 取 `saved.rows[id]` 和 `current.rows[id]`，给出两次的具体数值。只放与本行有关的依据，避免一次操作把整张表都标成变化。
- 对照函数将行分为新增 `added`、消失 `removed`、判定变化 `changedVerdict`、仅依据变化 `evidenceOnly`，未变行省略。输入变化另列 `changedInputs`。某条记录没测过时可用 `verdict:'unmeasured', evidence:null`，测得零应保留数值 0。若报告只列违规项，记录消失的含义要结合本次实际检查的范围再判定。
- 使用无循环的普通 JSON 值。对象字段顺序不影响比较。数组保留顺序，无序集合先按 ID 排序，有方向的路径保留方向。数值按题目的单位和精度统一后传入。模块不猜测容差、不解读颜色或翻译文案。
- 学生作答另存。编辑输入、替换对照或换题时，按题意清除失效作答。仅切换语言时按 ID 保留选择。未答或跳过传 `null`，只在学生明确选“没有”时传 `[]`。判分返回漏选 `missed` 与多选 `extra`。此函数用于“选出全部”，任选一个正确解的题应另写接受条件。
