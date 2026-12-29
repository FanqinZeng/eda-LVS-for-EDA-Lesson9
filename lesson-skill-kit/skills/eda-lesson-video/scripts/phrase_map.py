"""Compile paired recordings and measured phrase cuts to WebVTT and a seek map."""
import argparse
import html
import json
from fractions import Fraction
from pathlib import Path

from timeline import timestamp


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _rows(track):
    rate = track['sampleRate']
    _check(type(rate) is int and rate > 0, 'Invalid sample rate')
    rows = {}
    last = 0
    for q in track['cues']:
        key = q['cueId']
        _check(isinstance(key, str) and key.strip() and key not in rows, f'Invalid or duplicate cueId {key}')
        start, length, stop = q['startSample'], q['speechSamples'], q['stopSample']
        _check(all(type(v) is int for v in (start, length, stop)) and
               last <= start < start + length <= stop, f'{key}: invalid sample range')
        rows[key] = q
        last = stop
    _check(rows, 'Empty timeline')
    return rows


def _recorded(key, a, b):
    tracks = a.get('recordedParts'), b.get('recordedParts')
    _check(all(isinstance(t, list) and t for t in tracks) and len(tracks[0]) == len(tracks[1]),
           f'{key}: expected the same recorded parts on both tracks')
    rows = []
    for x, y in zip(*tracks):
        _check(x['id'] == y['id'], f'{key}: recorded parts out of order')
        sizes = [x['speechSamples'], y['speechSamples']]
        _check(all(type(n) is int and n > 0 for n in sizes), f'{key}: invalid recording length')
        rows.append(dict(id=x['id'], offset=[x['offset'], y['offset']],
                         text=[x['caption'], y['caption']], sizes=sizes))
    return rows


def align(first, second, cuts=None):
    """Each cut uses sample offsets from the start of its own cue, in track order."""
    left, right = _rows(first), _rows(second)
    if cuts is None:
        cuts = {}
    _check(left.keys() == right.keys(), 'Different cue IDs across tracks')
    _check(isinstance(cuts, dict) and cuts.keys() <= left.keys(), 'Unknown cue in cuts')
    table = {}
    for key, a in left.items():
        b = right[key]
        _check(a['sceneId'] == b['sceneId'] and a.get('eventIds', []) == b.get('eventIds', []),
               f'{key}: different scene or algorithm events')
        begin = [q['startSample'] for q in (a, b)]
        end = [q['startSample'] + q['speechSamples'] for q in (a, b)]
        stop = [q['stopSample'] for q in (a, b)]
        caption = [q['caption'] for q in (a, b)]
        recorded = 'recordedParts' in a or 'recordedParts' in b
        if recorded:
            _check(key not in cuts, f'{key}: manual cuts would override measured recordings')
            rows = _recorded(key, a, b)
        else:
            rows = cuts.get(key, [dict(id='whole', offset=[0, 0], text=caption)])
        _check(isinstance(rows, list) and rows, f'{key}: missing phrases')
        seen, parts = set(), []
        for row in rows:
            word, delta, text = row['id'], row['offset'], row['text']
            _check(isinstance(word, str) and word.strip() and word not in seen, f'{key}: invalid phrase ID')
            seen.add(word)
            _check(isinstance(text, list) and len(text) == 2 and all(isinstance(s, str) and s.strip()
                   and '\n' not in s and '\r' not in s for s in text), f'{key}/{word}: expected two lines')
            _check(isinstance(delta, list) and len(delta) == 2 and all(type(d) is int for d in delta),
                   f'{key}/{word}: expected two integer sample offsets')
            starts = [v+d for v, d in zip(begin, delta)]
            _check(all((parts[-1]['start'][i] < starts[i] if parts else starts[i] == begin[i])
                       and starts[i] < end[i] for i in (0, 1)), f'{key}/{word}: invalid phrase order or range')
            parts.append(dict(id=word, start=starts, text=text))
            if recorded:
                if len(parts) > 1:
                    _check(all(x <= y for x,y in zip(parts[-2]['audioEnd'], starts)),
                           f'{key}/{word}: recordings overlap')
                parts[-1]['audioEnd'] = [x+n for x,n in zip(starts, row['sizes'])]
        if recorded:
            _check(parts[-1]['audioEnd'] == end, f'{key}: recordings do not cover the cue')
        for i in (0, 1):
            _check(''.join(p['text'][i] for p in parts) == caption[i], f'{key}: track {i} transcript mismatch')
        table[key] = dict(parts=parts, speechEnd=end, stop=stop)
    return dict(rates=[first['sampleRate'], second['sampleRate']], cues=table)


def locate(table, key, track, sample):
    """Return a common pose and two absolute seek positions. Use unrounded samples."""
    cue = table['cues'][key]
    parts, end, stop = cue['parts'], cue['speechEnd'], cue['stop']
    _check(track in (0, 1) and parts[0]['start'][track] <= sample < stop[track],
           f'{key}: outside cue, stop is exclusive')
    tail = sample >= end[track]
    j = max(i for i, part in enumerate(parts) if part['start'][track] <= sample)
    following = parts[j+1]['start'] if j+1 < len(parts) else end
    voice_end = parts[j].get('audioEnd', following)
    holding = not tail and sample >= voice_end[track]
    if tail:
        a, b = end, stop
    elif holding:
        a, b = voice_end, following
    else:
        a, b = parts[j]['start'], voice_end
    fraction = (sample-a[track])/(b[track]-a[track])
    at = [float(x + (y-x)*fraction) if x < y else None for x, y in zip(a, b)]
    return dict(id=None if tail else parts[j]['id'], phase=1.0 if holding else float(fraction),
                holding=holding, sample=at,
                caption=['', ''] if tail else [s.strip() for s in parts[j]['text']],
                transcript=[''.join(p['text'][i] for p in parts[:j+1]).strip() for i in (0, 1)])


def at_pts(table, track, pts, num, den):
    """Use a display timestamp relative to the audio origin. No interpolation over n-1 frames."""
    _check(track in (0, 1) and type(pts) is int and all(type(n) is int and n > 0 for n in (num, den)),
           'Expected track 0 or 1, integer PTS and positive time base')
    scaled = pts*num*table['rates'][track]
    for key, cue in table['cues'].items():
        if cue['parts'][0]['start'][track]*den <= scaled < cue['stop'][track]*den:
            return dict(cueId=key, **locate(table, key, track, Fraction(scaled, den)))
    return None


def spans(table, track, scale):
    """Yield phrase spans at the requested frame or tick rate, always rounding up."""
    _check(type(scale) is int and scale > 0, 'Expected positive integer frames per second')
    rate = table['rates'][track]
    def first(samples):
        return (samples[track]*scale + rate-1)//rate
    by_time = sorted(table['cues'].items(), key=lambda row: row[1]['parts'][0]['start'][track])
    for key, cue in by_time:
        parts = cue['parts']
        for i, part in enumerate(parts):
            a = first(part['start'])
            b = first(parts[i+1]['start'] if i+1 < len(parts) else cue['speechEnd'])
            _check(a < b, f"{key}/{part['id']}: cannot resolve at {scale} ticks per second")
            yield dict(cueId=key, id=part['id'], firstFrame=a, stopFrame=b,
                       caption=part['text'][track].strip())


def webvtt(table, track):
    result = ['WEBVTT', '']
    for number, row in enumerate(spans(table, track, 1000), 1):
        a, b = row['firstFrame'], row['stopFrame']
        result.extend([str(number), timestamp(a)+' --> '+timestamp(b),
                       html.escape(row['caption'], quote=False), ''])
    return '\n'.join(result)+'\n'


def export(first, second, cuts, dest, fps=None):
    table = align(first, second, cuts)
    files = {'phrases.json': json.dumps(table, ensure_ascii=False, indent=2)+'\n',
             'first.vtt': webvtt(table, 0), 'second.vtt': webvtt(table, 1)}
    if fps is not None:
        frames = dict(fps=fps, tracks=[list(spans(table, i, fps)) for i in (0, 1)])
        files['frames.json'] = json.dumps(frames, ensure_ascii=False, indent=2)+'\n'
    dest.mkdir(parents=True, exist_ok=False)
    for name, text in files.items():
        (dest/name).write_text(text, encoding='utf-8')
    return table


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ('first', 'second'):
        cli.add_argument(key, type=Path)
    cli.add_argument('cuts', type=Path, help='Manual cuts JSON, or - when all timings come from WAV parts')
    cli.add_argument('output', type=Path)
    cli.add_argument('--fps', type=int, help='Also export the first visible frame of each phrase')
    args = cli.parse_args()
    try:
        data = [json.loads(p.read_text(encoding='utf-8')) for p in (args.first, args.second)]
        cuts = {} if str(args.cuts) == '-' else json.loads(args.cuts.read_text(encoding='utf-8'))
        table = export(*data, cuts, args.output, args.fps)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        cli.error(str(exc))
    print(len(table['cues']), 'cues,', sum(len(q['parts']) for q in table['cues'].values()), 'phrases')
