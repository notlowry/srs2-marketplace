"""Реальная принудительная блокировка intent и компенсация позднего успеха банка."""
import os
import uuid
import httpx
import pytest
from shared.core import uid
from tests.integration.conftest import Api, database
from tests.integration.test_api import wait_status


@pytest.fixture
def isolated_api():
    client=Api()
    yield client
    client.http.close()


def test_admin_blocks_pending_payment_and_refunds_late_bank_success(isolated_api,admin,seller):
    api=isolated_api
    customer=api.customer();product=api.product(seller,stock=2)
    order=api.checkout(customer,product).json()
    intent=api.request('POST','/v1/payments/intents',customer['token'],
        headers={'Idempotency-Key':str(uuid.uuid4())},json={'order_id':order['id']}).json()
    alert_id=uid()
    # Антифрод fixture для ещё не подтверждённой транзакции; блокировка — через API.
    with database('payment','migrator') as c:
        c.execute("INSERT INTO fraud_alerts VALUES(%s,%s,%s,'test_pending_risk',90,'open',NULL,now())",
                  (alert_id,intent['id'],customer['user']['id']))
    api.request('PATCH','/v1/admin/fraud-alerts/'+alert_id,customer['token'],expect=403,json={'status':'blocked'})
    api.request('PATCH','/v1/admin/fraud-alerts/'+alert_id,admin,json={'status':'blocked'})
    api.request('POST',intent['challenge_url'],customer['token'],expect=409,json={'method':'mock_alt_success'})
    wait_status(api,customer,order['id'],'failed')
    with database('inventory') as c:
        stock=c.execute('SELECT stock_quantity,reserved_quantity FROM inventory WHERE product_id=%s',(product['id'],)).fetchone()
        assert stock==dict(stock_quantity=2,reserved_quantity=0)
    control={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}
    state=httpx.get('http://mock-bank:8000/state',headers=control).json()
    assert state['intent:'+intent['id']]['charges']==0
    # Настоящий mock bank моделирует уже начатую внешнюю операцию, чей callback опоздал.
    late=httpx.post('http://mock-bank:8000/challenges/'+intent['id']+'/confirm',
        headers={'X-API-Key':os.environ['INTERNAL_API_KEY']},json={'method':'mock_alt_success'}).json()
    headers={'Content-Type':'application/json','X-Timestamp':late['timestamp'],'X-Signature':late['signature']}
    result=api.request('POST','/v1/payments/webhook',content=late['raw'],headers=headers).json()
    assert result['status']=='blocked'
    assert api.request('POST','/v1/payments/webhook',content=late['raw'],headers=headers).json()['duplicate']
    state=httpx.get('http://mock-bank:8000/state',headers=control).json()['intent:'+intent['id']]
    assert state['charges']==state['refunds']==1 and state['status']=='refunded'
    with database('payment') as c:
        row=c.execute('SELECT status,failure_reason FROM payments WHERE id=%s',(intent['id'],)).fetchone()
        assert row==dict(status='blocked',failure_reason='admin_block')
        assert c.execute('SELECT count(*) AS n FROM merchant_transactions WHERE payment_id=%s',(intent['id'],)).fetchone()['n']==0
    assert api.request('GET','/v1/orders/'+order['id'],customer['token']).json()['status']=='failed'
