"""Данные семи доменных БД и внешних хранилищ до/после stop/up, без JWT в файле."""
import argparse
import json
import os
from pathlib import Path
import uuid
import httpx
from pymongo import MongoClient
import redis
from tests.integration.conftest import Api, database, eventually

DOCUMENT = b'%PDF-1.7\nSynthetic persistence probe'

def inspect(probe, api, customer_token, merchant_token, admin_token):
    order = api.request('GET', '/v1/orders/' + probe['order_id'], customer_token).json()
    assert order['customer_id'] == probe['user_id']
    assert order['status'] == 'paid' and order['total_amount'] == '100.00'
    assert len(order['items']) == 1 and order['items'][0]['product_id'] == probe['product_id']
    addresses = api.request('GET', '/v1/users/me/addresses', customer_token).json()
    assert any(a['id'] == probe['address_id'] and a['street'] == 'Учебная' for a in addresses)
    cart = api.request('GET', '/v1/cart', customer_token).json()['items']
    assert len(cart) == 1 and cart[0]['quantity'] == 2 and cart[0]['product_id'] == probe['product_id']
    assert api.request('GET', probe['document_url'], admin_token).content == DOCUMENT
    with database('merchant') as c:
        assert c.execute('SELECT status FROM merchants WHERE id=%s', (probe['merchant_id'],)).fetchone()['status'] == 'active'
    with database('inventory') as c:
        row = c.execute('SELECT stock_quantity,reserved_quantity FROM inventory WHERE product_id=%s', (probe['product_id'],)).fetchone()
        assert row == {'stock_quantity': 7, 'reserved_quantity': 0}
    with database('payment') as c:
        payment = c.execute('SELECT status,card_token FROM payments WHERE id=%s', (probe['payment_id'],)).fetchone()
        assert payment['status'] == 'succeeded' and payment['card_token'].startswith('v1:')
        rows = c.execute('SELECT type,status FROM merchant_transactions WHERE payment_id=%s', (probe['payment_id'],)).fetchall()
        assert len(rows) == 2 and all(r['status'] == 'posted' for r in rows)
    with database('audit') as c:
        assert c.execute('SELECT count(*) n FROM audit_logs WHERE id=%s', (probe['event_id'],)).fetchone()['n'] == 1
    with MongoClient(os.environ['MONGO_URL'], serverSelectionTimeoutMS=3000) as mongo:
        task = mongo.notification.deliveries.find_one({'event_id': probe['event_id'], 'merchant_id': probe['merchant_id']})
        assert task and task['status'] == 'delivered' and task['attempt'] == 1
        assert task['history'][0]['response_code'] == 200
    catalog = api.request('GET', '/v1/products', params={'q': probe['title'], 'category_id': probe['category_id']}).json()
    assert catalog['search_backend'] == 'elasticsearch'
    assert any(p['id'] == probe['product_id'] for p in catalog['items'])
    state = httpx.get('http://mock-bank:8000/state', headers={'X-Demo-Control-Key': os.environ['DEMO_CONTROL_KEY']}).json()
    assert state['intent:' + probe['payment_id']]['status'] == 'succeeded'
    ledger = api.request('GET', '/v1/merchant/transactions', merchant_token).json()
    assert len(ledger['items']) == 2 and ledger['balance'] == '90.00'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['write','verify']);args=parser.parse_args()
    api=Api();path=Path('/app/artifacts/persistence-probe.json')
    cache=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True)
    admin=api.login('admin@demo.local','Demo-Password-2026!')['access_token']
    if args.phase=='write':
        merchant=api.merchant();mt=merchant['token']
        doc=api.request('POST','/v1/merchant/documents',mt,expect=201,files={'file':('probe.pdf',DOCUMENT,'application/pdf')},data={'doc_type':'kyc'}).json()
        queue=api.request('GET','/v1/admin/merchants',admin,params={'limit':100}).json()
        mid=next(m['id'] for m in queue if m['user_id']==merchant['user']['id'])
        api.request('POST','/v1/admin/merchants/'+mid+'/approve',admin)
        namespace=uuid.uuid4().hex;secret='probe-'+uuid.uuid4().hex
        httpx.post('http://mock-merchant-crm:8000/control',json={'namespace':namespace,'secret':secret,'fail_first':0},headers={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}).raise_for_status()
        api.request('PUT','/v1/merchant/webhook',mt,json={'url':'http://mock-merchant-crm:8000/webhooks/'+namespace,'secret':secret})
        product=api.product(mt,stock=8)
        customer=api.customer()
        order=api.checkout(customer,product).json()
        intent,result=api.pay(customer,order)
        assert result['status']=='succeeded'
        def ready():
            if api.request('GET','/v1/orders/'+order['id'],customer['token']).json()['status']!='paid': return False
            with database('payment') as c:
                return c.execute("SELECT id FROM outbox_events WHERE aggregate_id=%s AND event_type='payment.succeeded'",(intent['id'],)).fetchone()
        event=eventually(ready)
        api.request('POST','/v1/cart/items',customer['token'],expect=201,json={'product_id':product['id'],'quantity':2})
        probe=dict(email=customer['email'],merchant_email=merchant['email'],user_id=customer['user']['id'],merchant_id=mid,address_id=customer['address']['id'],document_url=doc['file_url'],order_id=order['id'],payment_id=intent['id'],event_id=str(event['id']),product_id=product['id'],title=product['title'],category_id=api.category_id,redis_key='persistence:probe:'+namespace)
        eventually(lambda:inspect(probe,api,customer['token'],mt,admin) is None)
        cache.set(probe['redis_key'],probe['order_id'])
        path.write_text(json.dumps(probe,ensure_ascii=False,indent=2))
        print('PASS write: подготовлены семь БД, KYC-файл, Redis, ES, Mongo и mock bank; JWT/секреты не записаны.')
    else:
        probe=json.loads(path.read_text());token=api.login(probe['email'])['access_token']
        mt=api.login(probe['merchant_email'])['access_token']
        inspect(probe,api,token,mt,admin)
        assert cache.get(probe['redis_key'])==probe['order_id']
        cache.delete(probe['redis_key'])
        print('PASS verify: stop/up сохранил пользователя, адрес, KYC, каталог, корзину, оплату, остатки, ledger, audit, Mongo history, ES, Redis и mock bank.')
    api.http.close()

if __name__=='__main__':main()
