import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from botocore.exceptions import BotoCoreError, ClientError
import jwt

from .demo import samples
from .engine import analyze, parse_transcript, tokens, watch_plan, stamp
from .database import Database
from . import auth, storage
from .youtube import fetch_captions

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
load_dotenv(ROOT / '.env.local')
DATA = Path(os.environ.get('SIGNALCUT_DATA_DIR', str(ROOT / 'data')))
db = None

def initialize():
    global db
    db = Database(DATA, '' if os.environ.get('SIGNALCUT_OFFLINE') == '1' else os.environ.get('DATABASE_URL', ''))
    try:
        db.initialize(os.environ.get('DATABASE_URL_UNPOOLED', '') if db.backend == 'postgres' else '')
    except SQLAlchemyError:
        db.close()
        raise RuntimeError('Database connection failed. Check DATABASE_URL and network access. Credentials are not displayed.') from None

def records():
    return db.list_recordings(auth.owner_id.get())

def save(record):
    return db.save(record, auth.owner_id.get())

def current_goal():
    return db.goal(auth.owner_id.get())

@asynccontextmanager
async def lifespan(app):
    if os.environ.get('VERCEL') == '1':
        required = ('DATABASE_URL', 'NEON_AUTH_BASE_URL', 'NEON_AUTH_JWKS_URL')
        missing = [key for key in required if not os.environ.get(key, '').strip()]
        if missing:
            raise RuntimeError('Missing Vercel environment variables: ' + ', '.join(missing))
        if os.environ.get('SIGNALCUT_OFFLINE') == '1':
            raise RuntimeError('Offline mode is disabled on Vercel.')
    if auth.configured() and not os.environ.get('NEON_AUTH_JWKS_URL'):
        raise RuntimeError('NEON_AUTH_JWKS_URL is required when Neon Auth is configured.')
    initialize()
    try:
        yield
    finally:
        db.close()

app = FastAPI(title='SignalCut', lifespan=lifespan)
allowed_hosts = ['127.0.0.1', 'localhost', 'testserver']
allowed_hosts += [host.strip() for host in os.environ.get('SIGNALCUT_ALLOWED_HOSTS', '').split(',') if host.strip()]
if os.environ.get('VERCEL_URL'):
    allowed_hosts.append(os.environ['VERCEL_URL'])
if os.environ.get('VERCEL_PROJECT_PRODUCTION_URL'):
    allowed_hosts.append(os.environ['VERCEL_PROJECT_PRODUCTION_URL'])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse({'detail': 'Database unavailable. Check the server connection and retry.'}, status_code=503)

@app.middleware('http')
async def local_boundary(request, call_next):
    origin = request.headers.get('origin')
    if origin and urlparse(origin).netloc != request.headers.get('host'):
        return JSONResponse({'detail': 'Cross-origin requests are not allowed.'}, status_code=403)
    owner = 'local'
    if auth.configured() and request.url.path.startswith('/api/') and request.url.path not in ('/api/config', '/api/health'):
        header = request.headers.get('authorization', '')
        if not header.lower().startswith('bearer '):
            return JSONResponse({'detail': 'Sign in to access your library.'}, status_code=401)
        try:
            owner = await run_in_threadpool(auth.verify_token, header[7:])
        except jwt.PyJWKClientConnectionError:
            return JSONResponse({'detail': 'Sign-in service temporarily unavailable.'}, status_code=503)
        except (jwt.PyJWTError, ValueError):
            return JSONResponse({'detail': 'Your sign-in has expired or is invalid. Sign in again.'}, status_code=401)
    context = auth.owner_id.set(owner)
    try:
        response = await call_next(request)
    finally:
        auth.owner_id.reset(context)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response

@app.exception_handler(BotoCoreError)
@app.exception_handler(ClientError)
async def storage_error(request, exc):
    return JSONResponse({'detail': 'Object storage unavailable. Please retry.'}, status_code=503)

@app.get('/api/config')
def public_config():
    if os.environ.get('SIGNALCUT_OFFLINE') == '1':
        return {'database': 'sqlite', 'auth_url': '', 'storage': False, 'realtime_url': '', 'function_url': '', 'ai_configured': False}
    branch = os.environ.get('NEON_BRANCH_ID', '')
    suffix = os.environ.get('NEON_FUNCTION_HOST_SUFFIX', '')
    return {'database': db.backend, 'auth_url': os.environ.get('NEON_AUTH_BASE_URL', ''),
            'storage': storage.configured(), 'realtime_url': os.environ.get('NEON_REALTIME_URL', ''),
            'function_url': f'https://{branch}-signalcut{suffix}' if branch and suffix else '',
            'ai_configured': bool(os.environ.get('NEON_AI_GATEWAY_TOKEN'))}

class Recording(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    duration: int = Field(gt=0, le=86400)
    kind: str = Field(default='Recording', max_length=40)
    private: bool = True
    url: str = Field(default='', max_length=2000)
    transcript: str = Field(default='', max_length=2_000_000)

    @field_validator('url')
    @classmethod
    def safe_url(cls, value):
        if value and (urlparse(value).scheme not in ('http', 'https') or not urlparse(value).hostname):
            raise ValueError('Source links must use http or https.')
        return value

class Goal(BaseModel):
    goal: str = Field(min_length=1, max_length=1000)

class Captions(BaseModel):
    transcript: str = Field(min_length=1, max_length=2_000_000)

class YouTubeImport(BaseModel):
    url: str = Field(max_length=2000)
    title: str = Field(min_length=1, max_length=200)
    private: bool = True

@app.post('/api/youtube', status_code=201)
async def import_youtube(payload: YouTubeImport):
    try:
        captions = await run_in_threadpool(fetch_captions, payload.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception:
        raise HTTPException(503, 'Could not retrieve YouTube captions right now. Try again or import an SRT/VTT file.') from None
    record = {'title': payload.title, 'duration': captions['duration'], 'kind': 'YouTube',
              'private': payload.private, 'url': payload.url, 'segments': captions['segments'], 'sample': False}
    return {'id': save(record), 'caption_count': captions['caption_count'], 'language': captions['language']}

@app.put('/api/recordings/{identity}/transcript')
def update_transcript(identity: str, payload: Captions):
    record = next((r for r in records() if r['id'] == identity), None)
    if not record:
        raise HTTPException(404, 'Recording not found.')
    try:
        record['segments'] = parse_transcript(payload.transcript, record['duration'])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if not db.update(identity, record, auth.owner_id.get()):
        raise HTTPException(404, 'Recording not found.')
    return {'updated': True}

@app.get('/api/health')
def health():
    db.ping()
    return {'status': 'ok', 'mode': 'local', 'database': db.backend, 'cloud_calls': db.backend == 'postgres'}

@app.get('/api/recordings')
def backlog():
    goal = current_goal()
    items = [analyze(r, goal) for r in records()]
    return {'goal': goal, 'recordings': items, 'total_seconds': sum(r['duration'] for r in items)}

@app.put('/api/goal')
def set_goal(payload: Goal):
    db.set_goal(payload.goal, auth.owner_id.get())
    return backlog()

@app.post('/api/demo')
def seed_demo():
    if any(r.get('sample') for r in records()):
        return {'added': 0}
    for r in samples():
        save(r)
    return {'added': 7}

@app.post('/api/recordings', status_code=201)
def add_recording(payload: Recording):
    record = payload.model_dump(exclude={'transcript'})
    try:
        record['segments'] = parse_transcript(payload.transcript, payload.duration) if payload.transcript.strip() else []
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    record['sample'] = False
    return {'id': save(record)}

@app.post('/api/import', status_code=201)
async def import_caption(file: UploadFile = File(...), title: str = Form(...), duration: int = Form(...),
                         private: bool = Form(True), url: str = Form('')):
    if Path(file.filename or '').suffix.lower() not in ('.srt', '.vtt', '.txt'):
        raise HTTPException(422, 'Upload an SRT, VTT, or timestamped TXT file.')
    raw = await file.read(2_000_001)
    if len(raw) > 2_000_000:
        raise HTTPException(413, 'Transcript exceeds 2 MB.')
    try:
        payload = Recording(title=title, duration=duration, private=private, url=url, transcript=raw.decode('utf-8-sig'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(422, 'Use a UTF-8 file, valid title, http(s) URL and duration of 1–86400 seconds.') from exc
    return add_recording(payload)

@app.delete('/api/recordings/{identity}')
def delete_recording(identity: str):
    record = next((r for r in records() if r['id'] == identity), None)
    if record and record.get('media'):
        storage.remove(record['media'])
    changed = db.delete(identity, auth.owner_id.get())
    if not changed:
        raise HTTPException(404, 'Recording not found.')
    return {'deleted': True}

MEDIA_TYPES = {'.mp4': 'video/mp4', '.webm': 'video/webm', '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.m4a': 'audio/mp4'}

class MediaRequest(BaseModel):
    extension: str = Field(max_length=8)
    key: str = Field(default='', max_length=200)

def media_record(identity):
    record = next((r for r in records() if r['id'] == identity), None)
    if not record:
        raise HTTPException(404, 'Recording not found.')
    if not storage.configured():
        raise HTTPException(409, 'Object storage is not configured.')
    if record.get('media'):
        raise HTTPException(409, 'This recording already has media.')
    return record

@app.post('/api/recordings/{identity}/media-upload')
def prepare_upload(identity: str, payload: MediaRequest):
    media_record(identity)
    if payload.extension not in MEDIA_TYPES:
        raise HTTPException(422, 'Unsupported media format.')
    return storage.upload_form(auth.owner_id.get(), payload.extension, MEDIA_TYPES[payload.extension])

@app.post('/api/recordings/{identity}/media-complete')
def complete_upload(identity: str, payload: MediaRequest):
    record = media_record(identity)
    if payload.extension not in MEDIA_TYPES:
        raise HTTPException(422, 'Unsupported media format.')
    try:
        asset = storage.inspect_upload(auth.owner_id.get(), payload.key, payload.extension, MEDIA_TYPES[payload.extension])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    record['media'] = asset
    if not db.update(identity, record, auth.owner_id.get()):
        raise HTTPException(404, 'Recording not found.')
    return {'attached': True}

@app.post('/api/recordings/{identity}/media')
async def upload_media(identity: str, file: UploadFile = File(...)):
    if os.environ.get('VERCEL') == '1':
        raise HTTPException(413, 'Use the direct storage upload flow.')
    record = next((r for r in await run_in_threadpool(records) if r['id'] == identity), None)
    if not record:
        raise HTTPException(404, 'Recording not found.')
    if not storage.configured():
        raise HTTPException(409, 'Neon Object Storage is not configured.')
    if record.get('media'):
        raise HTTPException(409, 'This recording already has a media attachment.')
    extension = Path(file.filename or '').suffix.lower()
    mime = {'.mp4': 'video/mp4', '.webm': 'video/webm', '.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.m4a': 'audio/mp4'}
    if extension not in mime:
        raise HTTPException(422, 'Use MP4, WebM, MP3, WAV, or M4A.')
    data = await file.read(100 * 1024 * 1024 + 1)
    if len(data) > 100 * 1024 * 1024:
        raise HTTPException(413, 'Media must be at most 100 MB.')
    if not data:
        raise HTTPException(422, 'The uploaded file is empty.')
    asset = await run_in_threadpool(storage.put, data, auth.owner_id.get(), extension, mime[extension])
    record['media'] = asset
    try:
        changed = await run_in_threadpool(db.update, identity, record, auth.owner_id.get())
        if not changed:
            raise HTTPException(404, 'Recording was removed during upload.')
    except Exception:
        await run_in_threadpool(storage.remove, asset)
        raise
    return {'attached': True}

@app.get('/api/recordings/{identity}/media')
def media_url(identity: str):
    record = next((r for r in records() if r['id'] == identity), None)
    if not record or not record.get('media'):
        raise HTTPException(404, 'Media not found.')
    return {'url': storage.signed_url(record['media']), 'expires_in': 300}

@app.get('/api/search')
def search(q: str = Query(min_length=1, max_length=1000), public_only: bool = False):
    wanted = tokens(q)
    matches = []
    for r in records():
        if public_only and r['private']:
            continue
        for m in analyze(r, q)['segments']:
            overlap = wanted & tokens(m['text'])
            if overlap:
                matches.append({**m, 'title': r['title'], 'recording_id': r['id'], 'private': r['private'], 'relevance': len(overlap)})
    matches.sort(key=lambda m: (-m['relevance'], -m['score']))
    return {'query': q, 'matches': matches[:25], 'method': 'Keyword retrieval, not a generated answer. Quotes are transcript evidence, not verified facts.'}

@app.get('/api/plan')
def plan(minutes: int = Query(default=5, ge=1, le=60), public_only: bool = False):
    return watch_plan([r for r in records() if not public_only or not r['private']], current_goal(), minutes * 60)

@app.get('/api/agent/backlog')
def agent_backlog():
    return {'goal': current_goal(), 'recordings': [analyze(r, current_goal()) for r in records() if not r['private']],
            'notice': 'Private recordings are withheld at the API boundary. Sample excerpts are fictional.'}

@app.get('/api/recordings/{identity}/draft')
def draft(identity: str):
    r = next((r for r in records() if r['id'] == identity), None)
    if not r:
        raise HTTPException(404, 'Recording not found.')
    if r['private']:
        raise HTTPException(403, 'Private recordings cannot be exported as team drafts.')
    result = analyze(r, current_goal())
    lines = [f"Review draft: {r['title']}", 'Fictional sample excerpts.' if r['sample'] else 'Transcript excerpts; claims have not been independently verified.', '']
    for m in result['highlights']:
        lines.append(f"[{stamp(m['start'])}] {m['text']}" + (f"\n{m['jump_url']}" if m['jump_url'] else ''))
        if m['flags']:
            lines.append('Caution: ' + ', '.join(m['flags']))
    if not result['highlights']:
        lines.append('No matching evidence for the current goal.')
    return {'text': '\n'.join(lines)}

app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')

@app.get('/')
def index():
    return FileResponse(ROOT / 'static' / 'index.html')
