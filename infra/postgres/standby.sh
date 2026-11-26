#!/bin/sh
set -eu
umask 077
chmod 700 "$PGDATA"
printf 'postgres:5432:replication:srs2_replicator:%s\n' "$REPLICATION_PASSWORD" > /var/lib/postgresql/.pgpass
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  pg_basebackup --host=postgres --username=srs2_replicator --pgdata="$PGDATA" --write-recovery-conf --wal-method=stream --checkpoint=fast --no-password
fi
exec postgres -c hot_standby=on -c max_connections=200 -c shared_buffers=64MB
