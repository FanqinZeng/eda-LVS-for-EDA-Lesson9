"""Compare a player's displayed tick and cue identity to an independent plan.

Python 3.9+, standard library. Supply one JSON record or '-' for stdin.
For the layout of the record and transfer limits, see references/ticks.md.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rounded(value):
    """Nearest integer, ties toward the larger tick. Input must be nonnegative."""
    a, b = value.numerator, value.denominator
    return (2 * a + b) // (2 * b)


def tick_at(widths, index, at, maximum):
    """Return the expected tick from an integer duration plan and a local [part, whole]."""
    require(isinstance(widths, (list, tuple)) and len(widths) > 0
            and all(type(w) is int and w > 0 for w in widths),
            'widths must be positive integers in a common unit')
    require(type(maximum) is int and maximum > 0, 'maximum must be a positive integer')
    require(type(index) is int and 0 <= index < len(widths), 'step index out of bounds')
    require(isinstance(at, (list, tuple)) and len(at) == 2
            and all(type(x) is int for x in at) and 0 <= at[0] <= at[1] and at[1] > 0,
            'at must be [part, whole] in the step, with 0 <= part <= whole and whole > 0')
    position = sum(widths[:index]) + widths[index] * Fraction(*at)
    return rounded(position * maximum / sum(widths))


def valid_id(name):
    return isinstance(name, str) and bool(name.strip())


def audit(case):
    """Compare one observation to its plan. A matching tick alone cannot prove the current step."""
    keys = {'plan', 'step', 'at', 'maximum', 'order', 'active', 'tick'}
    require(isinstance(case, dict) and keys <= case.keys()
            and not case.keys() - keys - {'widths'}, 'expected ' + ', '.join(sorted(keys)) + ', optional widths')
    plan, order = case['plan'], case['order']
    for name, ids in [('plan', plan), ('order', order)]:
        require(isinstance(ids, list) and all(valid_id(k) for k in ids), name + ' needs a list of step IDs')
    require(plan and len(plan) == len(set(plan)), 'plan needs unique step IDs')
    require(valid_id(case['step']) and case['step'] in plan, 'unknown expected step')
    require(valid_id(case['active']), 'missing active step ID')
    require(type(case['tick']) is int, 'tick must be an integer')
    widths = case.get('widths', [1] * len(plan))
    require(isinstance(widths, list) and len(widths) == len(plan), 'one width per planned step')
    index = plan.index(case['step'])
    maximum = case['maximum']
    expected = tick_at(widths, index, case['at'], maximum)
    issues = []
    if order != plan:
        different = next((i for i, (a, b) in enumerate(zip(plan, order)) if a != b),
                         min(len(plan), len(order)))
        issues.append(dict(channel='order', index=different, expected=plan[different:different+1],
                           seen=order[different:different+1]))
    for key, value in [('active', case['step']), ('tick', expected)]:
        if case[key] != value:
            issues.append(dict(channel=key, expected=value, seen=case[key]))
    # For this zero-based ruler, tick t covers [t-.5,t+.5), clipped at the ends.
    # Include both sides of a shared boundary, even for a step that ends exactly there.
    possible = []
    total, start = sum(widths), 0
    for key, width in zip(plan, widths):
        lo = rounded(Fraction(start * maximum, total))
        start += width
        hi = rounded(Fraction(start * maximum, total))
        if lo <= case['tick'] <= hi:
            possible.append(key)
    return dict(ok=not issues, expectedTick=expected, tickCouldBelongTo=possible, issues=issues)


def unique(pairs):
    data = {}
    for key, value in pairs:
        require(key not in data, 'duplicate key: ' + key)
        data[key] = value
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', nargs='?', help='one JSON case or - for stdin. Defaults to a two-step boundary.')
    args = p.parse_args()
    try:
        if args.file:
            raw = sys.stdin.read() if args.file == '-' else Path(args.file).read_text(encoding='utf-8')
            case = json.loads(raw, object_pairs_hook=unique)
        else:
            case = dict(plan=['ask', 'proof'], step='ask', at=[1, 1], maximum=9,
                        order=['ask', 'proof'], active='ask', tick=5)
        result = audit(case)
    except (ValueError, OSError) as exc:
        print('Invalid control:', exc, file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())

