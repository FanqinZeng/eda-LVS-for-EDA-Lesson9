import {gradeSet} from './evidence.mjs'

// Each count points to the evidence row that explains it. Read numbers with valueAsNumber.
export function gradeReview(counts, changed, selected) {
  const valid = n => Number.isSafeInteger(n) && n >= 0
  const issues = []
  for (const {id, expected, actual} of counts) {
    if (typeof id !== 'string' || !id.trim() || !valid(expected))
      throw new TypeError('Expected an evidence ID and a nonnegative integer')
    if (!valid(actual)) return {graded:false}
    if (actual !== expected) issues.push({id, kind:'count', actual, expected})
  }
  const result = gradeSet(changed, selected)
  if (!result.graded) return {graded:false}
  for (const kind of ['missed', 'extra'])
    for (const id of result[kind]) issues.push({id, kind})
  return {graded:true, pass:issues.length === 0, issues}
}

// Look up the *current* DOM: translating the exercise may have replaced every row.
export function focusEvidence(root, id) {
  const rows = [...root.querySelectorAll('details[data-key]')].filter(row => row.dataset.key === id)
  const summary = rows.length === 1 && rows[0].querySelector(':scope > summary')
  if (!summary) throw new Error('Need one evidence row with a summary for ' + id)
  rows[0].open = true
  summary.focus({preventScroll:true})
  summary.scrollIntoView({block:'center'})
}
