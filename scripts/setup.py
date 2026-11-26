"""Создаёт только локальные, исключённые из Git секреты и dev TLS сертификат."""
import base64
import os
from pathlib import Path
import secrets
import subprocess

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
env = ROOT / '.env'
if not env.exists():
    values = {k: secrets.token_hex(32) for k in ['POSTGRES_PASSWORD', 'JWT_SECRET', 'INTERNAL_API_KEY', 'BANK_SECRET', 'LOGISTICS_SECRET', 'DEMO_CONTROL_KEY', 'MONGO_PASSWORD']}
    values['ENCRYPTION_KEY'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    for domain in ['auth', 'merchant', 'catalog', 'inventory', 'order', 'payment', 'audit']:
        for role in ['APP', 'MIGRATOR']:
            values[f'{domain.upper()}_{role}_PASSWORD'] = secrets.token_hex(24)
    values.update(GATEWAY_PORT='8443', WEBHOOK_BACKOFF_SECONDS='169', WEBHOOK_WINDOW_SECONDS='86400', WEBHOOK_MAX_ATTEMPTS='10', RATE_CAPACITY='2000', RATE_REFILL='1000', SENSITIVE_LIMIT='1000')
    env.write_text(''.join(f'{k}={v}\n' for k, v in values.items()))
env.chmod(0o600)
if 'REPLICATION_PASSWORD=' not in env.read_text():
    with env.open('a') as output:
        output.write('REPLICATION_PASSWORD='+secrets.token_hex(32)+'\n')
    env.chmod(0o600)
certs = ROOT / 'certs'
certs.mkdir(exist_ok=True)
if not (certs / 'dev.key').exists():
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(certs / 'dev.key'), '-out', str(certs / 'dev.crt'), '-days', '365', '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost,DNS:gateway,IP:127.0.0.1'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    (certs / 'dev.key').chmod(0o600)
print('Готовы локальные .env и certs/dev.{crt,key}; существующие файлы сохранены.')
