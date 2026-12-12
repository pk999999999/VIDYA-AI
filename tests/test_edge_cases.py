import random
import unittest
from app.engine import analyze, parse_transcript, watch_plan, jump_link

class TriageEdgeCases(unittest.TestCase):
    def test_hinglish_preserved_and_no_speaker_invention(self):
        quote='[Speaker uncertain] Dekho, activation hi asli metric hai. ऑनबोर्डिंग सुधारो।'
        result=analyze({'segments':parse_transcript('[00:10] '+quote,90)},'activation')
        self.assertEqual(result['segments'][0]['text'],quote)
        self.assertIn('Audio / caption uncertainty',result['warnings'])
        self.assertNotIn('speaker',result['segments'][0])
    def test_missing_visuals_prerequisites_and_duplicate(self):
        result=analyze({'segments':parse_transcript('[00:00] Onboarding as you can see on this slide.\n[00:20] As we saw last time, onboarding.\n[00:40] As we saw last time, onboarding.',90)},'onboarding')
        self.assertIn('Visual context needed',result['warnings'])
        self.assertIn('Prior context needed',result['warnings'])
        self.assertIn('Repeated passage',result['segments'][2]['flags'])
        self.assertEqual(result['segments'][2]['score'],0)
    def test_plan_budget_and_overlap_invariants(self):
        rng=random.Random(47)
        for _ in range(100):
            rows=[]
            for n in range(4):
                segments=[{'id':i,'start':rng.randint(0,100),'end':200,'text':'onboarding activation trial'} for i in range(8)]
                rows.append({'id':str(n),'title':'Sample','private':False,'segments':segments})
            budget=rng.randint(10,600)
            result=watch_plan(rows,'onboarding activation',budget)
            self.assertLessEqual(result['seconds'],budget)
            self.assertEqual(result['seconds'],sum(c['end']-c['start'] for c in result['clips']))
            for i,a in enumerate(result['clips']):
                self.assertGreater(a['end'],a['start'])
                for b in result['clips'][i+1:]:
                    if a['recording_id']==b['recording_id']:
                        self.assertFalse(a['start']<b['end'] and a['end']>b['start'])
    def test_jump_links_preserve_video_identity(self):
        self.assertEqual(jump_link('https://www.youtube.com/watch?v=abc&t=4',75),'https://www.youtube.com/watch?v=abc&t=75')
        self.assertEqual(jump_link('https://example.com/video.mp4',75),'https://example.com/video.mp4#t=75')
        self.assertIsNone(jump_link('',75))
    def test_caption_formats_and_bounds(self):
        self.assertEqual(parse_transcript('WEBVTT\n\ncue-1\n00:00:01.000 --> 00:00:02.500 align:start\nHello\nworld',60)[0]['text'],'Hello world')
        for source in ['[00:60] invalid','[00:00] first\n[00:00] duplicate','1\n00:00:00 --> 00:01:01\nPast end']:
            with self.assertRaises(ValueError):parse_transcript(source,60)
