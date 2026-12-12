import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from fastapi.testclient import TestClient
from app import main
from app.engine import parse_transcript, analyze, watch_plan

class EvidenceTests(unittest.TestCase):
    def test_srt_and_vtt_exact_timestamps(self):
        for source in ['1\n00:12:30,000 --> 00:12:45,500\nActivation matters.\n', 'WEBVTT\n\n00:12:30.000 --> 00:12:45.500\nActivation matters.']:
            segments = parse_transcript(source, 900)
            self.assertEqual(segments[0]['start'], 750)
            self.assertEqual(segments[0]['end'], 765.5)
            self.assertEqual(segments[0]['text'], 'Activation matters.')

    def test_rejects_fabricated_or_invalid_timestamps(self):
        for source in ['No timestamps here', '[01:00] A\n[00:30] B', '[99:00] Too late', '1\n00:01:00 --> 00:00:30\nBackwards']:
            with self.assertRaises(ValueError):
                parse_transcript(source, 120)

    def test_claim_and_sales_pitch(self):
        r = {'segments': parse_transcript('[00:00] Activation goes up 3x.\n[00:30] Buy now with our discount code for activation.', 120)}
        result = analyze(r, 'activation')
        self.assertIn('Unverified claim', result['segments'][0]['flags'])
        self.assertEqual(result['segments'][0]['text'], 'Activation goes up 3x.')
        self.assertEqual(result['segments'][1]['score'], 0)

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict('os.environ', {'DATABASE_URL': '', 'NEON_AUTH_BASE_URL': '', 'NEON_AUTH_JWKS_URL': ''})
        self.environment.start()
        self.temp = tempfile.TemporaryDirectory()
        self.old = main.DATA
        main.DATA = Path(self.temp.name)
        self.client = TestClient(main.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None,None,None)
        main.DATA = self.old
        self.temp.cleanup()
        self.environment.stop()

    def test_demo_search_plan_privacy(self):
        self.assertEqual(self.client.post('/api/demo').json()['added'], 7)
        self.assertEqual(self.client.post('/api/demo').json()['added'], 0)
        records = self.client.get('/api/recordings').json()['recordings']
        missing = next(r for r in records if not r['segments'])
        self.assertEqual(missing['verdict'], 'Needs transcript')
        private = next(r for r in records if r['private'])
        self.assertEqual(self.client.get(f"/api/recordings/{private['id']}/draft").status_code, 403)
        exposed = self.client.get('/api/agent/backlog').json()['recordings']
        self.assertTrue(all(not r['private'] for r in exposed))
        hits = self.client.get('/api/search',params={'q':'reorg','public_only':True}).json()['matches']
        self.assertEqual(hits, [])
        hits = self.client.get('/api/search',params={'q':'free trials'}).json()['matches']
        self.assertTrue(hits)
        self.assertTrue(any('Possible disagreement' in h['flags'] for h in hits))
        plan = self.client.get('/api/plan?minutes=5').json()
        self.assertGreater(plan['seconds'], 0)
        self.assertLessEqual(plan['seconds'], 300)
        self.assertEqual(plan['seconds'],sum(c['end'] - c['start'] for c in plan['clips']))

    def test_import_persistence_goal_delete(self):
        response = self.client.post('/api/import', data={'title':'Test','duration':120,'private':'false'}, files={'file':('test.srt',b'1\n00:00:10,000 --> 00:00:30,000\nOnboarding activation experiment.','text/plain')})
        self.assertEqual(response.status_code, 201, response.text)
        identity = response.json()['id']
        result = self.client.put('/api/goal',json={'goal':'onboarding activation'}).json()
        self.assertEqual(result['recordings'][0]['verdict'], 'Watch')
        self.assertIn('Onboarding activation experiment.', self.client.get(f'/api/recordings/{identity}/draft').json()['text'])
        self.assertEqual(self.client.delete(f'/api/recordings/{identity}').status_code, 200)
        self.assertEqual(self.client.get('/api/recordings').json()['recordings'], [])

    def test_url_and_cross_origin_validation(self):
        result = self.client.post('/api/recordings',json={'title':'Bad','duration':60,'url':'javascript:alert(1)'})
        self.assertEqual(result.status_code, 422)
        self.assertEqual(self.client.post('/api/demo',headers={'Origin':'https://evil.example'}).status_code, 403)
        self.assertEqual(self.client.get('/api/health',headers={'Host':'evil.example'}).status_code, 400)

    def test_replace_captions_without_losing_recording(self):
        identity=self.client.post('/api/recordings',json={'title':'Missing captions','duration':90}).json()['id']
        self.assertEqual(self.client.get('/api/recordings').json()['recordings'][0]['verdict'],'Needs transcript')
        updated=self.client.put(f'/api/recordings/{identity}/transcript',json={'transcript':'[00:10] Onboarding activation experiment.'})
        self.assertEqual(updated.status_code,200)
        row=self.client.get('/api/recordings').json()['recordings'][0]
        self.assertEqual(row['id'],identity)
        self.assertEqual(row['verdict'],'Watch')
        self.assertEqual(self.client.put(f'/api/recordings/{identity}/transcript',json={'transcript':'No timestamp'}).status_code,422)
        self.assertEqual(self.client.get('/api/recordings').json()['recordings'][0]['segments'][0]['start'],10)

if __name__ == '__main__':
    unittest.main()
