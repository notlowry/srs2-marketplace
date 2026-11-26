from psycopg.types.json import Jsonb
from shared.db import db

def consume(e):
    with db() as c:
        # Event UUID глобально уникален, даже когда событие переигрывается в другой месяц.
        if c.execute('SELECT 1 FROM audit_registry WHERE id=%s',(e['event_id'],)).fetchone(): return
        # Аудит сохраняет технические идентификаторы и статусы, без исходного тела запроса/PII.
        allowed={'status','order_id','product_id','merchant_id','role','quantity','stock_quantity','category_id','document_id'}
        payload={k:v for k,v in e['payload'].items() if k in allowed}
        c.execute('INSERT INTO audit_logs VALUES(%s,%s,%s,%s,%s,%s,%s,%s,now())',(e['event_id'],e['trace_id'],e['service'],e.get('actor_id'),e['event_type'],e['event_type'].split('.')[0],e['aggregate_id'],Jsonb(payload)))
