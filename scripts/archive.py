"""Экспорт закрытых месячных partitions старше года без удаления hot данных.

JSONL из PostgreSQL сохраняет decimal digits. Архив приватный: orders содержит
зашифрованные снимки адресов. WORM/S3 подключается на следующем этапе deployment.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
from psycopg import sql
from scripts.migrate import connect


def cutoff():
    now=datetime.now(timezone.utc)
    return datetime(now.year-1,now.month,1,tzinfo=timezone.utc)


def export(domain, output):
    root=Path(output)
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    root.chmod(0o700)
    parent='audit_logs' if domain=='audit' else 'orders'
    files=[]
    with connect(domain) as conn, conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        partitions=conn.execute('SELECT relid::regclass::text FROM pg_partition_tree(%s::regclass) WHERE isleaf',(parent,)).fetchall()
        for (name,) in partitions:
            match=re.fullmatch(parent+r'_(\d{4})_(\d{2})',name)
            if not match: raise ValueError('Неизвестное имя partition')
            start=datetime(int(match[1]),int(match[2]),1,tzinfo=timezone.utc)
            number=start.year*12+start.month
            end=datetime(number//12,number%12+1,1,tzinfo=timezone.utc)
            if end>cutoff(): continue
            tables=[(name,sql.SQL('SELECT to_jsonb(t)::text FROM {} t ORDER BY created_at,id').format(sql.Identifier(name)))]
            if domain=='order':
                for child,ordering in [('order_items','id'),('order_status_history','changed_at,id')]:
                    query=sql.SQL('SELECT to_jsonb(t)::text FROM {} t WHERE order_id IN (SELECT id FROM {}) ORDER BY '+ordering).format(sql.Identifier(child),sql.Identifier(name))
                    tables.append((name+'-'+child,query))
            for label,query in tables:
                path=root/(label+'.jsonl.gz')
                # Повторный export в тот же каталог не перезаписывает свидетельство.
                count=0
                with path.open('xb') as target, gzip.GzipFile(fileobj=target,mode='wb',mtime=0) as compressed:
                    path.chmod(0o600)
                    with conn.cursor(name='srs2_archive') as cursor:
                        cursor.execute(query)
                        for (line,) in cursor:
                            compressed.write(line.encode()+b'\n')
                            count+=1
                files.append(dict(file=path.name,rows=count,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    manifest=dict(version=1,domain=domain,created_at=datetime.now(timezone.utc).isoformat(),
                  cutoff=cutoff().isoformat(),mode='copy_only_no_hot_deletion',files=files)
    path=root/'manifest.json'
    with path.open('x') as target: json.dump(manifest,target,indent=2)
    path.chmod(0o600)
    verify(root)
    return manifest


def verify(root):
    root=Path(root)
    manifest=json.loads((root/'manifest.json').read_text())
    if manifest['version']!=1: raise ValueError('Версия manifest не поддерживается')
    for item in manifest['files']:
        if Path(item['file']).name!=item['file']: raise ValueError('Путь вне архива')
        path=root/item['file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']: raise ValueError('SHA256 архива не совпадает')
        with gzip.open(path,'rt') as source:
            count=0
            for line in source:
                if not isinstance(json.loads(line),dict): raise ValueError('Строка не является объектом')
                count+=1
        if count!=item['rows']: raise ValueError('Количество строк не совпадает')
    return manifest


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('operation',choices=['export','verify'])
    parser.add_argument('--domain',choices=['audit','order'],default='audit')
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    result=export(args.domain,args.output) if args.operation=='export' else verify(args.output)
    print(json.dumps(result,indent=2))
