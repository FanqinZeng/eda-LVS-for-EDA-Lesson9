"""Compare hand-computed inputs to a lab's visible change list and return path.

Use Python 3.9+ without dependencies. See references/return.md for examples.
This checks the listed input fields, not scores, speech or the lesson's solver.
"""
import argparse
import json
import math
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value):
    require(isinstance(value, str) and value.strip(), 'expected a nonblank field ID')


def scalar(value, name):
    require(value is None or type(value) in (str, bool, int)
            or (type(value) is float and math.isfinite(value)), name + ' needs a scalar')


def fields(row, name):
    require(isinstance(row, dict), name + ' needs an object')
    for k, v in row.items():
        identifier(k)
        scalar(v, name + '.' + k)
    return row


def equal(a, b):
    # In Python False == 0, but an observed verdict is not a measured distance.
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def audit(case):
    """Return structured differences. Reject incomplete controls rather than guessing."""
    required = {'entry', 'final', 'changes', 'returned'}
    optional = {'undo', 'depthDelta', 'before', 'after'}
    require(isinstance(case, dict), 'expected a case object')
    require(required <= case.keys(), 'required fields: ' + ', '.join(sorted(required)))
    require(not case.keys() - required - optional, 'unknown top-level field')
    entry, final = (fields(case[k], k) for k in ('entry', 'final'))
    require(entry and entry.keys() == final.keys(), 'supply the same nonempty ID set for entry and final')
    changed = sorted(k for k in entry if not equal(entry[k], final[k]))
    require('undo' in case if changed else 'depthDelta' in case,
            'read the input after one undo for a change, or measure depthDelta for an unchanged return')
    require(changed or 'undo' not in case, 'an unchanged return must not undo an earlier edit')
    require(('before' in case) == ('after' in case), 'provide both comparison columns or omit both')
    require(isinstance(case['changes'], list), 'changes needs an array')
    observed = {}
    for row in case['changes']:
        require(isinstance(row, dict) and set(row) == {'id', 'before', 'after'},
                'each change needs id, before and after')
        k = row['id']
        identifier(k)
        require(k not in observed, 'duplicate change row: ' + k)
        scalar(row['before'], k)
        scalar(row['after'], k)
        observed[k] = row
    problems = []

    def error(where, k, kind, **values):
        problems.append(dict(channel=where, id=k, problem=kind, **values))

    def compare(where, expected, actual):
        for k in sorted(set(expected) | set(actual)):
            if k not in expected:
                error(where, k, 'unexpected', seen=actual[k])
            elif k not in actual:
                error(where, k, 'missing', expected=expected[k])
            elif not equal(expected[k], actual[k]):
                error(where, k, 'value', expected=expected[k], seen=actual[k])

    for side, table in [('before', entry), ('after', final)]:
        compare('changes.' + side, {k: table[k] for k in changed},
                {k: row[side] for k, row in observed.items()})
    checked = ['changes']
    for key, truth in [('returned', final), ('before', entry), ('after', final), ('undo', entry)]:
        if key in case:
            compare(key, truth, fields(case[key], key))
            checked.append(key)
    if 'depthDelta' in case:
        require(type(case['depthDelta']) is int, 'depthDelta needs an integer')
        compare('history', {'depthDelta': int(bool(changed))}, {'depthDelta': case['depthDelta']})
        checked.append('depthDelta')
    return dict(ok=not problems, checked=checked, fields=len(entry), changed=changed, issues=problems)


def unique(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, 'duplicate JSON key: ' + k)
        out[k] = v
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', nargs='?', help='one JSON case, or - for stdin. Defaults to the bundled example.')
    arg = p.parse_args().file
    try:
        path = Path(arg) if arg else Path(__file__).resolve().parents[1] / 'assets' / 'return.json'
        raw = sys.stdin.read() if arg == '-' else path.read_text(encoding='utf-8')
        report = audit(json.loads(raw, object_pairs_hook=unique))
    except (OSError, ValueError) as exc:
        print('Invalid comparison:', exc, file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
