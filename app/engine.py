"""Deterministic, evidence-preserving triage. No generated quotes or speaker guesses."""
import re
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

STOP = set('the a an is are in of to for and or on with what did anyone my about how i want learn this that it as at me'.split())
RULES = {
    'Sales pitch': r'\b(buy now|paid programme|paid program|discount code|enroll now|enrol now|our agency|subscribe to our|limited offer)\b',
    'Housekeeping': r'\b(can everyone hear|can you hear|mic check|welcome everyone|housekeeping|start in a few)\b',
    'Unverified claim': r'\b(\d+(?:\.\d+)?\s*(?:x|%|percent)|guaranteed|always works)\b',
    'Prior context needed': r'\b(as we saw last time|previous module|earlier episode|modules? [123]|last lesson)\b',
    'Visual context needed': r'\b(as you can see|on this slide|this diagram|this chart|shown here)\b',
    'Possible disagreement': r'\b(i disagree|disagree with|on the contrary|not convinced|but free trials)\b',
    'Audio / caption uncertainty': r'\b(inaudible|audio dropout|unintelligible|speaker uncertain|missing audio)\b',
}

def tokens(text):
    return set(re.findall(r'[^\W_]+', text.lower(), re.UNICODE)) - STOP

def seconds(value):
    parts = value.strip().replace(',', '.').split(':')
    if len(parts) not in (2, 3):
        raise ValueError('Use MM:SS or HH:MM:SS timestamps.')
    nums = [float(x) for x in parts]
    if any(x < 0 for x in nums) or any(x >= 60 for x in nums[1:]):
        raise ValueError('Invalid timestamp.')
    return sum(v * 60 ** i for i, v in enumerate(reversed(nums)))

def parse_transcript(text, duration):
    text = text.replace('\r', '').strip('\ufeff \n')
    segments = []
    if '-->' in text:
        for block in re.split(r'\n\s*\n', text):
            lines = block.splitlines()
            for i, line in enumerate(lines):
                if '-->' in line:
                    a, b = line.split('-->', 1)
                    body = ' '.join(lines[i + 1:]).strip()
                    if body:
                        segments.append({'start': seconds(a), 'end': seconds(b.strip().split()[0]), 'text': re.sub('<[^>]+>', '', body)})
                    break
    else:
        pattern = r'^\[?(\d{1,3}:\d{2}(?::\d{2})?(?:[.,]\d+)?)\]?\s+(.+)$'
        for line in text.splitlines():
            match = re.match(pattern, line.strip())
            if match:
                segments.append({'start': seconds(match[1]), 'text': match[2]})
            elif line.strip():
                if not segments:
                    raise ValueError('Transcript needs timestamps. Upload SRT/VTT or use [00:00] text on each line.')
                segments[-1]['text'] += ' ' + line.strip()
        for i, seg in enumerate(segments):
            seg['end'] = min(segments[i + 1]['start'] if i + 1 < len(segments) else seg['start'] + 60, duration)
    if not segments:
        raise ValueError('No timestamped speech found. Missing captions cannot be summarized honestly.')
    if len(segments) > 20000:
        raise ValueError('Too many transcript segments (maximum 20,000).')
    previous = -1
    for i, seg in enumerate(segments):
        if not 0 <= seg['start'] < seg['end'] <= duration or seg['start'] < previous:
            raise ValueError('Timestamps must be ordered, positive-length, and within the recording duration.')
        previous = seg['start']
        seg['id'] = i
    return segments

def stamp(value):
    value = int(value)
    return f'{value // 60:02d}:{value % 60:02d}'

def jump_link(url, start):
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.hostname in ('youtube.com', 'www.youtube.com', 'youtu.be', 'm.youtube.com'):
        query = parse_qs(parsed.query)
        query['t'] = [str(int(start))]
        return urlunparse(parsed._replace(query=urlencode(query, doseq=True)))
    return urlunparse(parsed._replace(fragment=f't={int(start)}'))

def analyze(record, goal):
    goal_words = tokens(goal)
    moments = []
    seen = set()
    for seg in record['segments']:
        flags = [name for name, pattern in RULES.items() if re.search(pattern, seg['text'], re.I)]
        words = tokens(seg['text'])
        overlap = sorted(words & goal_words)
        score = min(95, 25 + len(overlap) * 18)
        if 'Sales pitch' in flags or 'Housekeeping' in flags:
            score = max(0, score - 65)
        if 'Audio / caption uncertainty' in flags:
            score = max(0, score - 35)
        if 'Visual context needed' in flags:
            score = max(0, score - 15)
        key = re.sub(r'\W+', '', seg['text'].lower())
        if key in seen:
            flags.append('Repeated passage')
            score = 0
        seen.add(key)
        moments.append({**seg, 'score': score, 'flags': flags, 'matched': overlap,
                        'timestamp': stamp(seg['start']), 'jump_url': jump_link(record.get('url'), seg['start'])})
    ranked = sorted(moments, key=lambda s: (-s['score'], s['start']))
    useful = [m for m in ranked if m['score'] >= 43]
    score = ranked[0]['score'] if ranked else 0
    verdict = 'Watch' if score >= 61 else 'Skim' if score >= 43 else 'Skip'
    warnings = sorted({f for m in moments for f in m['flags']})
    if not moments:
        verdict = 'Needs transcript'
        warnings.append('No captions: content has not been analyzed')
    if record.get('sample'):
        warnings.append('Fictional sample excerpts; not a complete recording')
    if record.get('private'):
        warnings.append('Private: excluded from agent tools and share drafts')
    return {**record, 'segments': moments, 'highlights': useful[:5], 'score': score, 'verdict': verdict,
            'warnings': warnings, 'reason': f'{len(useful)} timestamped passages match your goal.' if useful else 'No matching evidence found for this goal; this is not a judgment of overall quality.',
            'mode': 'Local keyword heuristics; quotes preserved verbatim, claims not fact-checked'}

def watch_plan(records, goal, budget):
    candidates = []
    for record in records:
        for m in analyze(record, goal)['highlights']:
            candidates.append({**m, 'recording_id': record['id'], 'title': record['title'], 'private': record['private']})
    candidates.sort(key=lambda m: (-m['score'], m['start']))
    remaining = budget
    chosen = []
    intervals = {}
    for m in candidates:
        if remaining < 10:
            break
        start = m['start']
        end = min(m['end'], start + remaining, start + 90)
        if any(start < b and end > a for a, b in intervals.get(m['recording_id'], [])):
            continue
        intervals.setdefault(m['recording_id'], []).append((start, end))
        chosen.append({**m, 'end': end, 'clip_seconds': end - start, 'trimmed': end < m['end']})
        remaining -= end - start
    return {'clips': chosen, 'seconds': budget - remaining, 'budget_seconds': budget}
