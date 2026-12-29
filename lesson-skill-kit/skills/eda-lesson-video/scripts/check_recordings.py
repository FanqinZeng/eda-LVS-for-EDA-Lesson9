"""Build and retime a bilingual lower-bound search from synthetic PCM markers."""
import argparse
import json
import tempfile
import wave
from copy import deepcopy
from pathlib import Path

from phrase_map import align, at_pts, export, locate, spans, webvtt
from timeline import compose


def verify(ok, label):
    if not ok:
        raise AssertionError(label)


def marker(path, rate, n):
    # A single pulse marks the start. This is a timing test, not recorded narration.
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, rate, n, 'NONE', 'uncompressed'))
        w.writeframes(b'\x00\x20'+bytes((n-1)*2))


def build(root, lang, extra=0):
    rate, lengths, wait, tail = [(8000, [2801, 6023, 4002, 5700], 333, 220),
                                 (11025, [3973, 10471, 8851, 11025], 487, 421)][lang]
    folder = root/('retake' if extra else ('zh', 'en')[lang])
    folder.mkdir()
    lengths[1] += extra
    lines = []
    for n, (key, zh, en) in zip(lengths, [
            ('list', '在 2、5、5、9 里找第一个 5。下标从零开始。', 'Find the first 5 in 2, 5, 5, 9. Use zero-based indices.'),
            ('ask', '下标 2 命中，就停吗？', 'Index 2 matches. Stop here? '),
            ('move', '继续找左边，右边界移到 2。', 'Search left. Move the upper bound to 2. '),
            ('answer', '左边只剩 2 和 5，第一个 5 的下标为 1。', 'Only 2 and 5 remain. The first 5 has index 1.')]):
        marker(folder/(key+'.wav'), rate, n)
        lines.append(dict(id=key, wav=key+'.wav', caption=(zh, en)[lang]))
    lines[1]['pauseMs'] = wait
    intro = dict(cueId='in', sceneId='array', wav=lines[0]['wav'], caption=lines[0]['caption'])
    search = dict(cueId='search', sceneId='bisect', eventIds=['upper', 'found'],
                  parts=lines[1:], pauseMs=tail)
    source = folder/'cues.json'
    source.write_text(json.dumps(dict(cues=[intro, search]), ensure_ascii=False, indent=2), encoding='utf-8')
    compose(source, folder/'output', 24)
    return json.loads((folder/'output/timeline.json').read_text(encoding='utf-8'))


def exercise(root):
    a, b = build(root, 0), build(root, 1)
    table = export(a, b, {}, root/'paired', 24)
    # Independent, whole-track positions. The second rate is not divisible by 1000 or 24.
    bounds = [(2801, 8824, 11488, 15490, 21190), (3973, 14444, 19813, 28664, 39689)]
    count = 0
    for l, (code, track) in enumerate(zip(('zh', 'en'), (a, b))):
        intro, gap, move, answer, tail = bounds[l]
        rate = track['sampleRate']
        folder = root/code/'output'
        with wave.open(str(folder/'narration.wav')) as w:
            raw = w.readframes(w.getnframes())
            markers = [i for i in range(0, len(raw)//2) if raw[2*i+1]]
            verify(markers == [0, intro, move, answer], ('PCM markers', markers))
        vtt = (folder/'captions.vtt').read_text(encoding='utf-8')
        verify(vtt == webvtt(table, l), 'timeline and paired VTT differ')
        verify(list(spans(table, l, 24))[-1]['firstFrame'] == (47, 63)[l], 'early answer')
        for frame in range(track['frameCount']):
            # PTS in a 90 kHz stream. Read at the start of the displayed frame.
            view = at_pts(table, l, frame*3750, 1, 90000)
            at = frame*rate
            j = sum(at >= z*24 for z in bounds[l])
            expected = ['whole', 'ask', 'ask', 'move', 'answer', None][j]
            verify(view['id'] == expected and view['holding'] == (j == 2), (frame, view))
            verify(('下标为 1' in view['transcript'][0]) == (j >= 4), 'transcript revealed the answer')
            other = locate(table, 'search' if j else 'in', 1-l, view['sample'][1-l])
            verify(other['id'] == expected and abs(other['phase']-view['phase']) < 1e-9, 'pose changed')
            if j == 2:
                verify(view['phase'] == 1 and other['holding'], 'pause moved the pointer')
            if j == 3:
                verify(abs(view['phase']-(at/24-move)/(answer-move)) < 1e-9, 'wrong bound position')
            count += 1
        verify(at_pts(table, l, track['samples'], 1, rate) is None, 'past playback end')
    print(count, 'frames at 24 fps, both directions, original PCM, WebVTT and pauses PASS')

    longer = build(root, 0, 2100)
    revised = export(longer, b, {}, root/'revised', 24)
    before = at_pts(table, 0, 47, 1, 24)
    after = at_pts(revised, 0, 47, 1, 24)
    verify(before['id'] == 'answer' and after['id'] == 'move', 'stale animation')
    verify('下标为 1' not in after['transcript'][0], 'stale answer')
    verify(list(spans(revised, 0, 24))[-1]['firstFrame'] == 53, 'new answer frame')
    verify('00:00:02.199 -->' in webvtt(revised, 0) and webvtt(revised, 1) == webvtt(table, 1),
           'retake must shift only the recorded track')
    print('Retake +2100 samples. Frame 47 still moves the bound. First answer 47 → 53, other track 63.')

    absent = deepcopy(b)
    parts = absent['cues'][1]['recordedParts']
    parts[0]['speechSamples'] = parts[1]['offset']
    verify(locate(align(a, absent), 'search', 0, 9000)['sample'][1] is None, 'no matching hold')

    faults = [
        ('missing recordings', lambda q: q.pop('recordedParts')),
        ('swapped order', lambda q: q['recordedParts'].reverse()),
        ('overlap', lambda q: q['recordedParts'][1].update(offset=5)),
        ('stale length', lambda q: q['recordedParts'][-1].update(speechSamples=40)),
        ('stale text', lambda q: q.update(caption='stale'))]
    for label, damage in faults:
        bad = deepcopy(b)
        damage(bad['cues'][1])
        try:
            align(a, bad)
        except ValueError:
            continue
        raise AssertionError('Missed '+label)
    try:
        align(a, b, {'search': []})
    except ValueError as exc:
        verify('override' in str(exc), 'stale cuts rejected for the wrong reason')
    else:
        raise AssertionError('Manual offsets overwrote measured audio')
    print('Missing counterpart pause and', len(faults)+1, 'rejected timeline faults PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--example', type=Path, help='Retain synthetic inputs and outputs in a new folder')
    opt = parser.parse_args()
    if opt.example:
        opt.example.mkdir(parents=True, exist_ok=False)
        exercise(opt.example)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            exercise(Path(tmp))
