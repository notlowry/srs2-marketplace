"""Настоящий старый audit partition: экспорт, проверка целостности, отказ подмены."""
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid
import pytest
from scripts.archive import export, verify, cutoff
from tests.integration.conftest import database


def test_closed_partition_archive_and_tamper_detection(tmp_path):
    boundary=cutoff()
    number=boundary.year*12+boundary.month-2
    year,month=divmod(number,12)
    timestamp=datetime(year,month+1,15,tzinfo=timezone.utc)
    marker=str(uuid.uuid4())
    with database('audit','migrator') as conn:
        conn.execute("INSERT INTO audit_logs VALUES(%s,%s,'archive-test',NULL,'archive.probe','fixture',NULL,%s,%s)",
                     (marker,str(uuid.uuid4()),json.dumps({'fixture':'archive-integrity'}),timestamp))
    target=tmp_path/'archive'
    manifest=export('audit',target)
    assert manifest['mode']=='copy_only_no_hot_deletion'
    assert sum(item['rows'] for item in manifest['files'])>=1
    assert verify(target)==manifest
    with database('audit') as conn:
        assert conn.execute('SELECT 1 FROM audit_logs WHERE id=%s',(marker,)).fetchone()
    file=target/next(item['file'] for item in manifest['files'] if item['rows'])
    file.write_bytes(file.read_bytes()+b'corruption')
    with pytest.raises(ValueError,match='SHA256'): verify(target)
    evidence=Path('/app/artifacts/archive-summary.json')
    if evidence.parent.is_dir():
        evidence.write_text(json.dumps(dict(exported_rows=sum(i['rows'] for i in manifest['files']),
            cutoff=manifest['cutoff'],source_preserved=True,checksum_tamper_rejected=True,
            mode=manifest['mode'],worm=False),indent=2))
