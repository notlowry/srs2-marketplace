"""Экспорт фактической схемы PostgreSQL в DBML и JSON без содержимого таблиц."""
import json
import os
import re
from pathlib import Path
import psycopg
from psycopg.rows import dict_row

def main():
    output=Path('/app/artifacts');output.mkdir(exist_ok=True)
    schemas={}
    for domain in ['auth','merchant','catalog','inventory','order','payment','audit']:
        with psycopg.connect(host='postgres',dbname=domain+'_db',user=domain+'_migrator',password=os.environ[domain.upper()+'_MIGRATOR_PASSWORD'],row_factory=dict_row) as c:
            tables=[r['relname'] for r in c.execute("SELECT relname FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p') AND NOT relispartition ORDER BY relname").fetchall()]
            result={};lines=['// Фактическая DDL: registry/technical tables включены; partition children опущены.']
            enums=c.execute("SELECT t.typname,e.enumlabel FROM pg_type t JOIN pg_enum e ON e.enumtypid=t.oid ORDER BY t.typname,e.enumsortorder").fetchall()
            group={}
            for r in enums: group.setdefault(r['typname'],[]).append(r['enumlabel'])
            for name,values in group.items(): lines+=['Enum '+name+' {']+['  '+v for v in values]+['}']
            for table in tables:
                columns=c.execute('SELECT a.attname,format_type(a.atttypid,a.atttypmod) AS type,a.attnotnull FROM pg_attribute a WHERE a.attrelid=%s::regclass AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum',(table,)).fetchall()
                constraints=c.execute('SELECT conname,pg_get_constraintdef(oid) AS definition FROM pg_constraint WHERE conrelid=%s::regclass ORDER BY conname',(table,)).fetchall()
                indexes=c.execute("SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='public' AND tablename=%s ORDER BY indexname",(table,)).fetchall()
                partition=c.execute('SELECT pg_get_partkeydef(%s::regclass) AS key',(table,)).fetchone()['key']
                result[table]={'columns':columns,'constraints':constraints,'indexes':indexes,'partition_key':partition}
                lines+=['Table '+table+' {']
                for col in columns:
                    typ=col['type'].replace('character varying','varchar').replace('timestamp with time zone','timestamptz')
                    flags=' [not null]' if col['attnotnull'] else ''
                    lines+=['  '+col['attname']+' '+typ+flags]
                keys=[]
                for con in constraints:
                    match=re.match(r'(PRIMARY KEY|UNIQUE) \(([^)]+)\)',con['definition'])
                    if match: keys+=['    ('+match[2]+') ['+('pk' if match[1]=='PRIMARY KEY' else 'unique')+']']
                if keys: lines+=['  indexes {']+keys+['  }']
                notes=[r['definition'] for r in constraints]+[r['indexdef'] for r in indexes]
                if partition: notes+=['PARTITION BY '+partition]
                lines+=['  Note: '+json.dumps('; '.join(notes),ensure_ascii=False),'}']
            for table,data in result.items():
                for con in data['constraints']:
                    m=re.match(r'FOREIGN KEY \(([^)]+)\) REFERENCES ([^(]+)\(([^)]+)\)',con['definition'])
                    if m:
                        local,remote,target=m.groups()
                        if ',' not in local: lines+=['Ref: '+table+'.'+local+' > '+remote+'.'+target]
                        else: lines+=['Ref: '+table+'.('+local+') > '+remote+'.('+target+')']
            (output/(domain+'-physical.dbml')).write_text('\n'.join(lines)+'\n')
            schemas[domain]=result
    (output/'schema-actual.json').write_text(json.dumps(schemas,ensure_ascii=False,indent=2))
    print('Экспортированы 7 фактических DBML и schema-actual.json без данных/секретов.')

if __name__=='__main__': main()
