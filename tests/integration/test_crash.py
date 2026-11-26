"""Запуск отдельно с docker-compose.crash-test.yml, не входит в обычный прогон."""
import os
import time
import uuid
import pytest
from tests.integration.conftest import database,eventually

@pytest.mark.skipif(os.environ.get('RUN_CRASH_TEST')!='1',reason='Требуется явный compose crash profile')
def test_outbox_ack_crash_restart_dedup(api):
    customer=api.customer()
    def create_event():
        r=api.request('GET','/v1/cart',customer['token'],expect=None)
        return r.status_code==200
    eventually(create_event,30)
    # Добавление позиции инициирует реальное order.cart_changed событие.
    from scripts.seed import identifier
    r=api.request('POST','/v1/cart/items',customer['token'],expect=201,json={'product_id':identifier('phone'),'quantity':1})
    time.sleep(6)
    eventually(create_event,30)
    def published():
        with database('order') as c:
            rows=c.execute("SELECT * FROM outbox_events WHERE event_type='order.cart_changed' AND payload->>'actor_id'=%s ORDER BY created_at DESC",(customer['user']['id'],)).fetchall()
            return rows[0] if rows and rows[0]['published'] else False
    event=eventually(published,30)
    def audited():
        with database('audit') as c: return c.execute('SELECT count(*) n FROM audit_logs WHERE id=%s',(event['id'],)).fetchone()['n']==1
    eventually(audited,30)
