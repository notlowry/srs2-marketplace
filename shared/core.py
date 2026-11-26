import base64
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import hmac
import json
import logging
import os
import secrets
import uuid
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

trace = ContextVar('trace', default=None)
log = logging.getLogger('marketplace')
logging.basicConfig(level=logging.INFO, format='%(message)s')

class Error(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message
        super().__init__(message)

def require(ok, status=409, message='Операция недоступна'):
    if not ok:
        raise Error(status, message)

def uid():
    return str(uuid.uuid4())

def now():
    return datetime.now(timezone.utc)

def money(value):
    return str(Decimal(str(value)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP))

def encode(value):
    if isinstance(value, Decimal): return money(value)
    if isinstance(value, (uuid.UUID,)): return str(value)
    if isinstance(value, datetime): return value.isoformat()
    raise TypeError(type(value).__name__)

def dumps(value):
    return json.dumps(value, default=encode, sort_keys=True, separators=(',', ':'), ensure_ascii=False)

def clean(value):
    return json.loads(dumps(value))

def fingerprint(value):
    return hashlib.sha256(dumps(value).encode()).hexdigest()

def encrypt(value):
    nonce = secrets.token_bytes(12)
    cipher = AESGCM(base64.urlsafe_b64decode(os.environ['ENCRYPTION_KEY']))
    return 'v1:' + base64.urlsafe_b64encode(nonce + cipher.encrypt(nonce, value.encode(), b'marketplace-v1')).decode()

def decrypt(value):
    require(value.startswith('v1:'), 500, 'Неизвестная версия шифрования')
    raw = base64.urlsafe_b64decode(value[3:])
    return AESGCM(base64.urlsafe_b64decode(os.environ['ENCRYPTION_KEY'])).decrypt(raw[:12], raw[12:], b'marketplace-v1').decode()

def sign(secret, timestamp, body):
    return hmac.new(secret.encode(), str(timestamp).encode() + b'.' + body, hashlib.sha256).hexdigest()

def verify(secret, timestamp, body, signature):
    try:
        require(abs(now().timestamp() - int(timestamp)) <= 300, 401, 'Подпись просрочена')
    except (ValueError, TypeError):
        raise Error(401, 'Некорректный timestamp')
    require(hmac.compare_digest(sign(secret, timestamp, body), signature or ''), 401, 'Неверная подпись')

@dataclass
class Context:
    token: str = ''
    trace_id: str = ''
    key: str = ''
    caller: str = ''
    actor: dict | None = None

    def identity(self, role=None):
        if self.actor is None:
            try:
                self.actor = jwt.decode(self.token, os.environ['JWT_SECRET'], algorithms=['HS256'], audience='marketplace', issuer='marketplace-auth')
            except jwt.InvalidTokenError:
                raise Error(401, 'Неверный или просроченный access token')
        require(role is None or self.actor['role'] == role, 403, 'Недостаточно прав')
        return self.actor['sub']

    def internal(self, *callers):
        require(self.caller in callers, 403, 'Внутренняя операция недоступна')

def event(conn, ctx, event_type, aggregate_id, payload):
    from psycopg.types.json import Jsonb
    eid = uid()
    envelope = dict(event_id=eid, event_type=event_type, aggregate_id=str(aggregate_id), occurred_at=now().isoformat(), trace_id=ctx.trace_id or uid(), actor_id=ctx.actor.get('sub') if ctx.actor else None, service=os.environ.get('SERVICE', 'seed'), payload=clean(payload))
    conn.execute('INSERT INTO outbox_events(id,aggregate_id,event_type,payload,published,created_at) VALUES(%s,%s,%s,%s,false,now())', (eid, aggregate_id, event_type, Jsonb(envelope)))
    return envelope

def record(message, **fields):
    log.info(dumps(dict(message=message, trace_id=trace.get(), service=os.environ.get('SERVICE'), **fields)))
