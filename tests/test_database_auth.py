import json
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from app import main, auth
from app.database import Database

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()
    def test_legacy_copy_is_idempotent_and_preserves_original(self):
        with sqlite3.connect(self.path/'signalcut.db') as con:
            con.execute('CREATE TABLE recordings (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            con.execute('CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            con.execute('INSERT INTO recordings VALUES (?,?)',('legacy',json.dumps({'title':'Old record','segments':[]})))
            con.execute('INSERT INTO settings VALUES (?,?)',('goal','Keep existing focus'))
        con.close()
        db=Database(self.path);db.initialize();db.initialize()
        self.assertEqual(len(db.list_recordings()),1)
        self.assertEqual(db.goal(),'Keep existing focus')
        db.delete('legacy');db.initialize()
        self.assertEqual(db.list_recordings(),[])
        db.close()
        con=sqlite3.connect(self.path/'signalcut.db');self.assertEqual(con.execute('SELECT count(*) FROM recordings').fetchone()[0],1);con.close()
    def test_owner_scoping_and_restart(self):
        db=Database(self.path);db.initialize();identity=db.save({'title':'Private A'},'alice');db.set_goal('Alice focus','alice')
        self.assertEqual(db.list_recordings('bob'),[])
        self.assertFalse(db.update(identity,{'title':'Stolen'},'bob'))
        self.assertFalse(db.delete(identity,'bob'))
        db.close();db=Database(self.path);db.initialize()
        self.assertEqual(db.list_recordings('alice')[0]['title'],'Private A')
        self.assertEqual(db.goal('alice'),'Alice focus');db.close()
    def test_invalid_url_does_not_expose_password(self):
        with self.assertRaises(ValueError) as error: Database(self.path,'mysql://user:private-secret@example.com/db')
        self.assertNotIn('private-secret',str(error.exception))

class JwtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    def test_signature_issuer_and_expiry_enforced(self):
        client=SimpleNamespace(get_signing_key_from_jwt=lambda token:SimpleNamespace(key=self.key.public_key()))
        claims={'sub':'alice','iss':'https://auth.example.test','exp':time.time()+300}
        with patch.dict(os.environ,{'NEON_AUTH_BASE_URL':'https://auth.example.test/neondb/auth','NEON_AUTH_JWKS_URL':'https://auth.example.test/jwks'}),patch('app.auth.jwks_client',return_value=client):
            self.assertEqual(auth.verify_token(jwt.encode(claims,self.key,algorithm='RS256')),'alice')
            for bad in [{**claims,'exp':time.time()-30},{**claims,'iss':'https://attacker.test'}]:
                with self.assertRaises(jwt.PyJWTError):auth.verify_token(jwt.encode(bad,self.key,algorithm='RS256'))
            with self.assertRaises(jwt.PyJWTError):auth.verify_token(jwt.encode(claims,'different-key',algorithm='HS256'))

class ProtectedApiTests(unittest.TestCase):
    def test_unauthenticated_and_cross_user_requests(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(main,'DATA',Path(tmp)),patch.dict(os.environ,{'DATABASE_URL':'','NEON_AUTH_BASE_URL':'https://auth.test','NEON_AUTH_JWKS_URL':'https://auth.test/jwks'}):
            with TestClient(main.app) as client:
                self.assertEqual(client.get('/api/recordings').status_code,401)
                self.assertEqual(client.get('/api/config').status_code,200)
                with patch('app.auth.verify_token',return_value='alice'):
                    record=client.post('/api/recordings',headers={'Authorization':'Bearer alice'},json={'title':'Alice','duration':60,'transcript':'[00:00] Onboarding activation.'}).json()
                with patch('app.auth.verify_token',return_value='bob'):
                    headers={'Authorization':'Bearer bob'}
                    self.assertEqual(client.get('/api/recordings',headers=headers).json()['recordings'],[])
                    self.assertEqual(client.delete('/api/recordings/'+record['id'],headers=headers).status_code,404)
                    self.assertEqual(client.get('/api/recordings/'+record['id']+'/media',headers=headers).status_code,404)
                    self.assertEqual(client.get('/api/recordings/'+record['id']+'/draft',headers=headers).status_code,404)
                with patch('app.auth.verify_token',side_effect=jwt.InvalidTokenError):
                    self.assertEqual(client.get('/api/recordings',headers={'Authorization':'Bearer bad'}).status_code,401)
