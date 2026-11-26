from contextlib import contextmanager, ExitStack
import os
import threading
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from psycopg_pool import PoolTimeout
from psycopg import OperationalError

_pool = None
_pool_lock = threading.Lock()
_read_pool = None
_read_pool_lock = threading.Lock()

@contextmanager
def db():
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ConnectionPool(os.environ['DATABASE_URL'], min_size=1, max_size=24, timeout=5, kwargs={'row_factory': dict_row, 'connect_timeout': 3, 'options': '-c statement_timeout=7000 -c lock_timeout=5000'})
    with _pool.connection() as connection:
        with connection.transaction():
            yield connection

@contextmanager
def read_db():
    """Только Catalog display reads. При lag/ошибке — primary; Saga всегда db()."""
    global _read_pool
    from shared.core import record
    url=os.environ.get('DATABASE_READ_URL')
    with db() as primary, ExitStack() as stack:
        selected=primary
        if url:
            try:
                if _read_pool is None:
                    with _read_pool_lock:
                        if _read_pool is None:
                            _read_pool=ConnectionPool(url,min_size=0,max_size=8,timeout=1,
                                kwargs={'row_factory':dict_row,'connect_timeout':1,
                                        'options':'-c statement_timeout=1000 -c default_transaction_read_only=on'})
                lsn=primary.execute('SELECT pg_current_wal_lsn() AS lsn').fetchone()['lsn']
                replica=stack.enter_context(_read_pool.connection(timeout=1))
                stack.enter_context(replica.transaction())
                fresh=replica.execute('SELECT pg_is_in_recovery() AND pg_last_wal_replay_lsn()>=%s::pg_lsn AS fresh',(lsn,)).fetchone()['fresh']
                if fresh: selected=replica
            except (OperationalError,PoolTimeout):
                stack.close()
            record('sql_read_route',target='replica' if selected is not primary else 'primary_fallback')
        yield selected

def lock(conn, value):
    conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (str(value),))

def one(conn, query, args=(), status=404):
    from shared.core import require
    row = conn.execute(query, args).fetchone()
    require(row, status, 'Ресурс не найден')
    return row
