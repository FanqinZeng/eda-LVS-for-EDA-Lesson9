"""Try the recorded-phrase tools on a timing exercise with two narration speeds."""
import argparse
import json
from copy import deepcopy
from pathlib import Path

from phrase_map import align, locate, spans, webvtt


def exercise():
    # Example offsets, not real recordings. Path delay 3+6 ns, budget 8 ns.
    cuts = {'timing': [
        dict(id='ask', offset=[0, 0], text=['能按时到达吗？', 'Can the signal arrive on time? ']),
        dict(id='move', offset=[8000, 49600], text=['走完两段。', 'Trace both edges. ']),
        dict(id='sum', offset=[24000, 64800], text=['延迟共 9 纳秒。', 'The delay totals 9 ns. ']),
        dict(id='slack', offset=[36800, 72000], text=['裕量为负一纳秒。', 'Slack is −1 ns.'])
    ]}
    def voice(i, rate, tail):
        intro = dict(cueId='in', sceneId='intro', startSample=0, speechSamples=rate,
                     stopSample=rate, caption=['预算 8 纳秒。', 'Budget 8 ns.'][i])
        trial = dict(cueId='timing', sceneId='wave', startSample=rate, speechSamples=6*rate,
                     stopSample=7*rate+tail, caption=''.join(p['text'][i] for p in cuts['timing']))
        return dict(sampleRate=rate, cues=[intro, trial])
    return voice(0, 8000, 4800), voice(1, 16000, 22400), cuts


def verify(ok, label):
    if not ok:
        raise AssertionError(label)


def test():
    a, b, cuts = exercise()
    table = align(a, b, cuts)
    # Hand-derived absolute times include the one-second introduction.
    s = locate(table, 'timing', 0, 24000)
    verify(s['id'] == 'move' and s['sample'][1] == 73200, 'expected target at 4.575 s')
    verify(10 + 8*s['phase'] == 14, 'arrow halfway from x=10 to x=18')
    naive = 16000 + (24000-8000)/(60800-8000)*(134400-16000)
    verify(locate(table, 'timing', 1, naive)['id'] == 'ask', 'bad control must still be asking')
    print('Arrow at x=14. Source 3.000 s → target 4.575 s. Whole-cue scaling lands on the question.')
    boundaries = [[8000, 16000, 32000, 44800, 56000, 60800],
                  [16000, 65600, 80800, 88000, 112000, 134400]]
    ids = ['ask', 'move', 'sum', 'slack', None]
    n = 0
    for lang, marks in enumerate(boundaries):
        for j, (x, y) in enumerate(zip(marks, marks[1:])):
            for at in (x, (x+y)//2, y-1):
                s = locate(table, 'timing', lang, at)
                verify(s['id'] == ids[j], ('wrong phrase', lang, j, at))
                verify(all((word in line) == (j >= 3) for word, line in
                           zip(('负一', '−1'), s['transcript'])), 'answer timing')
                other = locate(table, 'timing', 1-lang, s['sample'][1-lang])
                verify(other['id'] == s['id'] and abs(other['phase']-s['phase']) < 1e-9, 'pose drift')
                verify(abs(other['sample'][lang]-at) < 1e-7, 'round trip')
                if j == 4:
                    verify(s['caption'] == ['', ''], 'tail is silent')
                n += 1
    for lang, span in enumerate(['00:00:05.600 --> 00:00:07.000', '00:00:05.500 --> 00:00:07.000']):
        blocks = webvtt(table, lang).strip().split('\n\n')[1:]
        word = ('负一', '−1')[lang]
        verify(len(blocks) == 5 and blocks[-1].splitlines()[:2] == ['5', span] and word in blocks[-1]
               and all(word not in row for row in blocks[:-1]), 'early or missing VTT answer')
        last = list(spans(table, lang, 24))[-1]
        verify(last['firstFrame'] == (135, 132)[lang] and last['stopFrame'] == 168,
               'a frame must not reveal the slack before the marked time')
    print('At 24 fps, frame 134 would reveal the first answer early. First legal frames 135 and 132.')
    no_tail = deepcopy(b)
    no_tail['cues'][-1]['stopSample'] = 112000
    verify(locate(align(a, no_tail, cuts), 'timing', 0, 56100)['sample'][1] is None,
           'a missing pause must not seek into the next cue')
    print(n, 'bidirectional samples, both subtitle tracks, prediction, silence and missing pause PASS')

    faults = [
        ('missing scene', lambda a,b,c: b['cues'].pop()),
        ('changed event', lambda a,b,c: b['cues'][1].update(eventIds=['other'])),
        ('bad start', lambda a,b,c: c[0].update(offset=[1, 0])),
        ('stale caption', lambda a,b,c: c[2].update(text=['总和是 8。', '8 ns.'])),
        ('duplicate phrase', lambda a,b,c: c[1].update(id='ask')),
        ('reordered offset', lambda a,b,c: c[2].update(offset=[24000, 42000])),
        ('start in pause', lambda a,b,c: c[-1].update(offset=[36800, 97000])),
        ('millisecond collision', lambda a,b,c: c[2].update(offset=[24000, 71999])),
    ]
    for name, damage in faults:
        a, b, plan = exercise()
        damage(a, b, plan['timing'])
        try:
            webvtt(align(a, b, plan), 1)
        except ValueError:
            continue
        raise AssertionError('Missed '+name)
    # Two marks 2 ms apart are distinct in VTT but collapse at 24 fps.
    a, b, plan = exercise()
    plan['timing'][2]['offset'][1] = 71968
    narrow = align(a, b, plan)
    webvtt(narrow, 1)
    try:
        list(spans(narrow, 1, 24))
    except ValueError:
        print(len(faults)+1, 'negative controls detected, including a frame collision')
    else:
        raise AssertionError('Missed a subtitled phrase shorter than one frame')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--example', type=Path, help='Also write the three input files to a new folder')
    args = parser.parse_args()
    test()
    if args.example:
        args.example.mkdir(parents=True, exist_ok=False)
        for name, obj in zip(('first', 'second', 'cuts'), exercise()):
            (args.example/(name+'.json')).write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
