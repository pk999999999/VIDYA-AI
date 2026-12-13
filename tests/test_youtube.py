import unittest
from types import SimpleNamespace
from unittest.mock import patch
from app.youtube import video_id, fetch_captions

class YouTubeTests(unittest.TestCase):
    def test_url_validation(self):
        self.assertEqual(video_id('https://youtu.be/L110osBj5Kk'), 'L110osBj5Kk')
        for url in ['https://youtube.com.evil.test/watch?v=L110osBj5Kk', 'http://localhost', 'https://youtu.be/invalid']:
            with self.assertRaises(ValueError): video_id(url)

    def test_preserves_real_timing(self):
        track = SimpleNamespace(language_code='en', language='English', is_generated=False, fetch=lambda:[SimpleNamespace(start=12.5, duration=2.25, text='Exact quote')])
        with patch('app.youtube.YouTubeTranscriptApi') as api:
            api.return_value.list.return_value = [track]
            result = fetch_captions('https://youtu.be/L110osBj5Kk')
        self.assertEqual(result['segments'][0], {'id':0,'start':12.5,'end':14.75,'text':'Exact quote'})
        self.assertEqual(result['duration'],15)

    def test_no_captions(self):
        with patch('app.youtube.YouTubeTranscriptApi') as api:
            api.return_value.list.return_value = []
            with self.assertRaises(ValueError): fetch_captions('https://youtu.be/L110osBj5Kk')
