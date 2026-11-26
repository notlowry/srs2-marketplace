"""Версионированные SQL, checksum и отдельные роли. Запускается отдельным job."""
import hashlib
import os
from pathlib import Path
import psycopg
from psycopg import sql

DOMAINS = ['auth', 'merchant', 'catalog', 'inventory', 'order', 'payment', 'audit']

def connect(domain=None, role='migrator'):
    return psycopg.connect(host='postgres', dbname=f'{domain}_db' if domain else 'postgres', user=f'{domain}_{role}' if domain else 'postgres', password=os.environ[f'{domain.upper()}_{role.upper()}_PASSWORD'] if domain else os.environ['POSTGRES_PASSWORD'], autocommit=True)

def partitions(c, domain):
    from datetime import datetime, timezone
    table = 'orders' if domain == 'order' else 'audit_logs'
    now = datetime.now(timezone.utc)
    for delta in range(-13, 14):
        number = now.year * 12 + now.month - 1 + delta
        y, m = divmod(number, 12)
        endy, endm = divmod(number + 1, 12)
        name = f'{table}_{y}_{m+1:02}'
        c.execute(sql.SQL('CREATE TABLE IF NOT EXISTS {} PARTITION OF {} FOR VALUES FROM ({}) TO ({})').format(sql.Identifier(name), sql.Identifier(table), sql.Literal(f'{y}-{m+1:02}-01'), sql.Literal(f'{endy}-{endm+1:02}-01')))

def main():
    with connect() as root:
        for domain in DOMAINS:
            for role in ['app', 'migrator']:
                name = f'{domain}_{role}'
                if not root.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', (name,)).fetchone():
                    root.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD {}').format(sql.Identifier(name), sql.Literal(os.environ[f'{domain.upper()}_{role.upper()}_PASSWORD'])))
            db = f'{domain}_db'
            if not root.execute('SELECT 1 FROM pg_database WHERE datname=%s', (db,)).fetchone():
                root.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(sql.Identifier(db), sql.Identifier(f'{domain}_migrator')))
            root.execute(sql.SQL('REVOKE CONNECT ON DATABASE {} FROM PUBLIC').format(sql.Identifier(db)))
            root.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(db), sql.Identifier(f'{domain}_app')))
        root.execute('REVOKE CONNECT ON DATABASE postgres FROM PUBLIC')
        root.execute('REVOKE CONNECT ON DATABASE template1 FROM PUBLIC')
    for domain in DOMAINS:
        with connect(domain) as c:
            c.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
            c.execute('CREATE TABLE IF NOT EXISTS schema_migrations(version varchar PRIMARY KEY, checksum varchar NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())')
            for path in sorted((Path('/app/migrations') / domain).glob('*.sql')):
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                row = c.execute('SELECT checksum FROM schema_migrations WHERE version=%s', (path.name,)).fetchone()
                if row:
                    assert row[0] == digest, f'Миграция изменена: {domain}/{path.name}'
                    continue
                with c.transaction():
                    c.execute(path.read_text(), prepare=False)
                    c.execute('INSERT INTO schema_migrations(version,checksum) VALUES(%s,%s)', (path.name, digest))
            if domain in ('order', 'audit'):
                partitions(c, domain)
            runtime = sql.Identifier(f'{domain}_app')
            c.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(runtime))
            c.execute(sql.SQL('GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO {}').format(runtime))
            c.execute(sql.SQL('REVOKE ALL ON schema_migrations FROM {}').format(runtime))
            if domain == 'audit':
                c.execute(sql.SQL('REVOKE UPDATE,DELETE,TRUNCATE ON ALL TABLES IN SCHEMA public FROM {}').format(runtime))
            if domain == 'order':
                c.execute(sql.SQL('REVOKE UPDATE,DELETE,TRUNCATE ON order_registry FROM {}').format(runtime))
                c.execute(sql.SQL('REVOKE DELETE,TRUNCATE ON orders FROM {}').format(runtime))
                children=c.execute("SELECT inhrelid::regclass::text FROM pg_inherits WHERE inhparent='orders'::regclass").fetchall()
                for child in children:
                    c.execute(sql.SQL('REVOKE DELETE,TRUNCATE ON {} FROM {}').format(sql.Identifier(child[0]),runtime))
        print(f'{domain}_db: миграции и права применены', flush=True)

if __name__ == '__main__':
    main()
