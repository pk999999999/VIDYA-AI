import os
from contextvars import ContextVar
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from jwt import PyJWKClient

owner_id = ContextVar('owner_id', default='local')

def configured():
    return os.environ.get('SIGNALCUT_OFFLINE') != '1' and bool(os.environ.get('NEON_AUTH_BASE_URL'))

@lru_cache(maxsize=4)
def jwks_client(url):
    return PyJWKClient(url, cache_keys=True, lifespan=300, timeout=10)

def verify_token(token):
    base = urlsplit(os.environ['NEON_AUTH_BASE_URL'])
    issuer = f'{base.scheme}://{base.netloc}'
    key = jwks_client(os.environ['NEON_AUTH_JWKS_URL']).get_signing_key_from_jwt(token)
    claims = jwt.decode(token, key.key, algorithms=['RS256', 'ES256', 'EdDSA'], issuer=issuer,
                        options={'require': ['exp', 'sub', 'iss'], 'verify_aud': False})
    if not isinstance(claims['sub'], str) or not 1 <= len(claims['sub']) <= 255:
        raise jwt.InvalidTokenError('Invalid user identifier')
    return claims['sub']
