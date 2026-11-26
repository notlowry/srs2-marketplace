"""Отдельная LOGIN/REPLICATION роль; пароль не передаётся через argv/stdout."""
import os
from psycopg import sql
from scripts.migrate import connect

with connect() as conn:
    if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='srs2_replicator'").fetchone():
        conn.execute('CREATE ROLE srs2_replicator LOGIN REPLICATION')
    conn.execute(sql.SQL('ALTER ROLE srs2_replicator PASSWORD {}').format(sql.Literal(os.environ['REPLICATION_PASSWORD'])))
print('Роль репликации готова; прикладные роли не изменены.')
