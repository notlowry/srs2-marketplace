import json
from pathlib import Path
import psycopg
import pytest
from tests.integration.conftest import database

SPEC=json.loads(Path('docs/schema.json').read_text())

@pytest.mark.parametrize('domain',SPEC)
def test_source_columns_types_nullability(domain):
    with database(domain) as c:
        for table,cols in SPEC[domain].items():
            found={r['column_name']:r for r in c.execute('SELECT * FROM information_schema.columns WHERE table_schema=\'public\' AND table_name=%s',(table,)).fetchall()}
            for col in cols:
                assert col['name'] in found,(domain,table,col)
                actual=found[col['name']]
                assert (actual['is_nullable']=='YES')==col['nullable'],(domain,table,col,actual['is_nullable'])
                typ=col['type']
                if typ.startswith(('decimal','numeric')):
                    precision,scale=map(int,typ[typ.index('(')+1:-1].split(','))
                    assert actual['numeric_precision']==precision and actual['numeric_scale']==scale
                else:
                    expected={'int':'int4','boolean':'bool','varchar':'varchar'}.get(typ,typ.split('(')[0])
                    assert actual['udt_name']==expected,(domain,table,col,actual['udt_name'])
                    if '(' in typ: assert actual['character_maximum_length']==int(typ.split('(')[1][:-1])
                if col['unique']:
                    assert c.execute('SELECT 1 FROM pg_index i JOIN pg_class t ON t.oid=i.indrelid JOIN pg_attribute a ON a.attrelid=t.oid AND a.attnum=ANY(i.indkey) WHERE t.relname=%s AND a.attname=%s AND i.indisunique AND array_length(i.indkey::int[],1)=1',(table,col['name'])).fetchone()
                if col['ref']:
                    target=col['ref'].split('.')[0]
                    if target=='orders': target='order_registry'
                    assert c.execute("SELECT 1 FROM pg_constraint k JOIN pg_attribute a ON a.attrelid=k.conrelid AND a.attnum=ANY(k.conkey) WHERE k.contype='f' AND k.conrelid=%s::regclass AND a.attname=%s AND k.confrelid=%s::regclass",(table,col['name'],target)).fetchone(),(domain,table,col)

@pytest.mark.parametrize('domain',SPEC)
def test_role_isolation(domain):
    import os
    for other in SPEC:
        if other==domain: continue
        with pytest.raises(psycopg.OperationalError,match='permission denied'):
            psycopg.connect(host='postgres',dbname=other+'_db',user=domain+'_app',password=os.environ[domain.upper()+'_APP_PASSWORD'],connect_timeout=3)
    with database(domain) as c:
        role=c.execute('SELECT rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname=current_user').fetchone()
        assert not any(role.values())
        assert not c.execute("SELECT 1 FROM pg_foreign_server").fetchone()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with c.transaction(): c.execute('CREATE TABLE forbidden(id int)')

@pytest.mark.parametrize('statement',['UPDATE audit_logs SET payload=NULL WHERE false','DELETE FROM audit_logs WHERE false','TRUNCATE audit_logs','UPDATE audit_registry SET created_at=now() WHERE false','DELETE FROM audit_registry WHERE false','TRUNCATE audit_registry'])
def test_audit_append_only(statement):
    with database('audit') as c:
        with pytest.raises(psycopg.errors.InsufficientPrivilege): c.execute(statement)

def test_audit_child_partitions_append_only():
    from psycopg import sql
    with database('audit') as c:
        children=c.execute("SELECT inhrelid::regclass::text name FROM pg_inherits WHERE inhparent='audit_logs'::regclass").fetchall()
        assert len(children)>=3
        for child in children:
            for pattern in ('UPDATE {} SET payload=NULL WHERE false','DELETE FROM {} WHERE false','TRUNCATE {}'):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with c.transaction(): c.execute(sql.SQL(pattern).format(sql.Identifier(child['name'])))

@pytest.mark.parametrize('domain,table',[('order','orders'),('audit','audit_logs')])
def test_monthly_partition_pruning_and_global_uuid(domain,table):
    with database(domain) as c:
        parts=c.execute('SELECT count(*) n FROM pg_inherits WHERE inhparent=%s::regclass',(table,)).fetchone()['n']
        assert parts>=3
        plan=c.execute(f"EXPLAIN (FORMAT JSON) SELECT * FROM {table} WHERE created_at>=date_trunc('month',now()) AND created_at<date_trunc('month',now())+interval '1 month'").fetchone()['QUERY PLAN']
        assert 'Subplans Removed' in str(plan) or parts==1
        primary=c.execute('SELECT pg_get_constraintdef(oid) d FROM pg_constraint WHERE conrelid=%s::regclass AND contype=\'p\'',(table,)).fetchone()['d']
        assert 'id, created_at' in primary

def test_named_constraints_and_single_success():
    for domain,table,name in [('inventory','inventory','chk_stock'),('catalog','reviews','chk_rating'),('order','cart_items','chk_cart_qty'),('order','order_items','chk_qty')]:
        with database(domain) as c: assert c.execute('SELECT 1 FROM pg_constraint WHERE conname=%s AND conrelid=%s::regclass',(name,table)).fetchone()
    with database('payment') as c:
        index=c.execute("SELECT indexdef FROM pg_indexes WHERE indexname='uq_payment_succeeded'").fetchone()['indexdef']
        assert 'UNIQUE' in index and 'succeeded' in index and 'WHERE' in index

def test_registry_global_identity_and_no_orphan():
    import uuid
    order_id=str(uuid.uuid4());customer_id=str(uuid.uuid4())
    with database('order','migrator') as c:
        try:
            c.execute("INSERT INTO orders VALUES(%s,%s,1,'KZT','pending','courier','{}','registry-test',now(),NULL)",(order_id,customer_id))
            with pytest.raises(psycopg.errors.UniqueViolation):
                with c.transaction():
                    c.execute("INSERT INTO orders VALUES(%s,%s,1,'KZT','pending','courier','{}','registry-test-2',now()-interval '1 month',NULL)",(order_id,customer_id))
            with pytest.raises(psycopg.errors.RaiseException,match='registry without row'):
                with c.transaction():
                    c.execute("INSERT INTO order_registry VALUES(%s,now(),%s,'orphan')",(str(uuid.uuid4()),customer_id))
                    c.execute('SET CONSTRAINTS ALL IMMEDIATE')
        finally: c.rollback()
