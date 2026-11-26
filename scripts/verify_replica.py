"""Реальная standby/read routing/fallback проверка только своего Compose-проекта."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
BASE=['docker','compose','-f','docker-compose.yml','-f','docker-compose.replica.yml']
PROBE='''
import json
from shared.db import read_db
from psycopg.errors import ReadOnlySqlTransaction
with read_db() as c:
    row=c.execute('SELECT pg_is_in_recovery() AS standby,current_database() AS database').fetchone()
print(json.dumps(row))
'''


def run(args):
    return subprocess.check_output(args,cwd=ROOT,text=True).strip()


def probe():
    output=run(BASE+['exec','-T','catalog','python','-c',PROBE])
    return json.loads(output.splitlines()[-1])


def await_standby():
    end=time.monotonic()+30
    while time.monotonic()<end:
        result=probe()
        if result['standby']: return result
        time.sleep(.25)
    raise AssertionError('Не дождались read routing на standby')


def main():
    report={'captured_at':datetime.now(timezone.utc).isoformat(),'project':'srs2-marketplace'}
    try:
        report['healthy_read']=await_standby()
        readonly=run(BASE+['exec','-T','catalog','python','-c',PROBE.replace("row=c.execute('SELECT pg_is_in_recovery() AS standby,current_database() AS database').fetchone()", "try:\n        c.execute('UPDATE products SET title=title WHERE false')\n    except ReadOnlySqlTransaction:\n        row={'write_rejected':True}\n    else:\n        raise AssertionError('Standby разрешила UPDATE')")])
        assert json.loads(readonly.splitlines()[-1])['write_rejected']
        report['standby_write_rejected']=True
        marker=str(uuid.uuid4())
        body=run(['curl','--cacert','certs/dev.crt','-fsS','-H','Trace-ID: '+marker,
                  'https://localhost:8443/v1/products?q=replica-'+marker])
        assert json.loads(body)['search_backend']=='elasticsearch'
        logs=run(BASE+['logs','--since','10s','--no-log-prefix','catalog'])
        assert any(marker in line and '"target":"replica"' in line.replace(' ','') for line in logs.splitlines())
        report['https_catalog_replica_trace']=marker
        run(BASE+['stop','postgres-replica'])
        started=time.monotonic()
        fallback=probe()
        assert not fallback['standby'] and fallback['database']=='catalog_db'
        report['stopped_replica_primary_fallback']=dict(fallback,seconds=round(time.monotonic()-started,3))
    finally:
        run(BASE+['start','postgres-replica'])
    report['recovered_read']=await_standby()
    report['status']='passed'
    path=ROOT/'artifacts/public/replica-summary.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(path.relative_to(ROOT),json.dumps(report,ensure_ascii=False),flush=True)


if __name__=='__main__': main()
