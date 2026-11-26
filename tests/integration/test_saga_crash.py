import os
import uuid
import pytest
from tests.integration.conftest import database,eventually

@pytest.mark.skipif(os.environ.get('RUN_SAGA_CRASH_TEST')!='1',reason='Требуется явный compose saga crash profile')
def test_crash_between_reserve_and_order_recovers(api,seller):
    customer=api.customer();product=api.product(seller,stock=2)
    eventually(lambda:api.request('GET','/v1/cart',customer['token'],expect=None).status_code==200,30)
    api.request('POST','/v1/cart/items',customer['token'],expect=201,json={'product_id':product['id'],'quantity':1})
    key=str(uuid.uuid4());body={'delivery_method':'courier','address_id':customer['address']['id']}
    def attempt():return api.request('POST','/v1/orders',customer['token'],expect=None,headers={'Idempotency-Key':key},json=body)
    first=attempt();assert first.status_code==503,first.text
    def recovered():
        r=attempt()
        assert r.status_code in (201,409,503),r.text
        return r.json() if r.status_code==201 else False
    order=eventually(recovered,60)
    assert order['status']=='pending'
    with database('order') as c:
        assert c.execute('SELECT count(*) n FROM orders WHERE customer_id=%s AND idempotency_key=%s',(customer['user']['id'],key)).fetchone()['n']==1
    with database('inventory') as c:
        assert c.execute('SELECT reserved_quantity FROM inventory WHERE product_id=%s',(product['id'],)).fetchone()['reserved_quantity']==1
        assert c.execute('SELECT count(*) n FROM inventory_reservations WHERE order_id=%s',(order['id'],)).fetchone()['n']==1
    assert api.request('GET','/v1/cart',customer['token']).json()['items']==[]
