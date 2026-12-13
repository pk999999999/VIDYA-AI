"""Retrieve public YouTube captions with their original timestamps."""
import math
import re
from urllib.parse import urlparse, parse_qs
from requests import Session
from youtube_transcript_api import YouTubeTranscriptApi

class TimedSession(Session):
    def request(self, *args, **kwargs):
        kwargs.setdefault('timeout', (5, 20))
        return super().request(*args, **kwargs)

def video_id(url):
    parsed = urlparse(url.strip())
    if parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port:
        raise ValueError('Use an HTTPS YouTube video URL.')
    host = (parsed.hostname or '').lower()
    candidate = ''
    if host == 'youtu.be':
        candidate = parsed.path.strip('/')
    elif host in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
        if parsed.path == '/watch':
            candidate = parse_qs(parsed.query).get('v', [''])[0]
        elif parsed.path.startswith(('/shorts/', '/live/', '/embed/')):
            candidate = parsed.path.strip('/').split('/')[-1]
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', candidate):
        raise ValueError('Enter a valid YouTube video URL.')
    return candidate

def fetch_captions(url):
    identity = video_id(url)
    with TimedSession() as session:
        options = list(YouTubeTranscriptApi(http_client=session).list(identity))
        if not options:
            raise ValueError('No accessible captions were found for this video.')
        track = next((t for t in options if t.language_code.startswith('en') and not t.is_generated), None)
        track = track or next((t for t in options if t.language_code.startswith('en')), None) or options[0]
        fetched = track.fetch()
    segments = [{'start':float(s.start), 'end':float(s.start+s.duration), 'text':s.text.strip()} for s in fetched if s.text.strip() and s.duration > 0]
    if not segments or len(segments) > 20000:
        raise ValueError('Captions are empty or exceed the 20,000 segment limit.')
    if any(not math.isfinite(s['start']) or not math.isfinite(s['end']) or s['start'] < 0 or s['end'] > 86400 for s in segments):
        raise ValueError('Invalid caption timestamps or video exceeds 24 hours.')
    segments.sort(key=lambda s:s['start'])
    for i, segment in enumerate(segments):
        segment['id'] = i
    return {'segments':segments, 'duration':math.ceil(max(s['end'] for s in segments)), 'language':track.language, 'caption_count':len(segments)}
