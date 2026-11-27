from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import csv
import io
import json
import os
import time
import uuid
import httpx
import jwt
from openpyxl import load_workbook
from pymongo import MongoClient
import redis
from shared.core import dumps,fingerprint,sign
from tests.integration.conftest import database,eventually,BASE

EXPECTED='''POST /v1/auth/register
POST /v1/auth/login
POST /v1/auth/refresh
GET /v1/products
GET /v1/products/{id}
POST /v1/products
PATCH /v1/products/{id}
POST /v1/reviews
GET /v1/cart
POST /v1/users/me/addresses
GET /v1/users/me/addresses
POST /v1/cart/items
PATCH /v1/cart/items/{id}
DELETE /v1/cart/items/{id}
POST /v1/orders
GET /v1/orders
GET /v1/orders/{id}
POST /v1/payments/intents
POST /v1/payments/webhook
PUT /v1/merchant/inventory/{product_id}
POST /v1/merchant/orders/{id}/confirm
GET /v1/merchant/transactions
POST /v1/merchant/payouts
GET /v1/merchant/transactions/export
POST /v1/merchant/documents
GET /v1/merchant/orders
PUT /v1/merchant/webhook
POST /v1/admin/merchants/{id}/approve
PATCH /v1/admin/products/{id}/block
PATCH /v1/admin/categories/{id}/commission
PATCH /v1/admin/users/{id}/block
GET /v1/admin/fraud-alerts
PATCH /v1/admin/fraud-alerts/{id}
PATCH /v1/admin/reviews/{id}/hide
GET /v1/admin/merchants'''

def catalog_visibility(name,started,check):
    end=started+3
    while time.monotonic()<end:
        if check():
            elapsed=time.monotonic()-started
            from pathlib import Path
            path=Path('/app/artifacts/catalog-visibility.json')
            if path.parent.is_dir():
                results=json.loads(path.read_text()) if path.exists() else {}
                results[name]={'seconds':round(elapsed,4),'target_seconds':3,'passed':elapsed<=3}
                path.write_text(json.dumps(results,indent=2))
            assert elapsed<=3
            return
        time.sleep(.05)
    raise AssertionError(f'{name}: каталог не обновился за 3 секунды')

def wait_status(api,customer,id,status):
    def check():
        result=api.request('GET','/v1/orders/'+id,customer['token']).json()
        return result if result['status']==status else False
    return eventually(check)

def test_01_openapi_exact_operations(api):
    assert len(EXPECTED.splitlines())==35
    for line in EXPECTED.splitlines():
        method,path=line.split()
        assert method.lower() in api.openapi['paths'][path]
    schemas=api.openapi['components']['schemas']
    assert set(schemas['Checkout']['required'])=={'delivery_method','address_id'}
    assert set(schemas['Intent']['required'])=={'order_id'}
    assert schemas['Checkout']['additionalProperties'] is False
    for line in EXPECTED.splitlines():
        method,path=line.split()
        operation=api.openapi['paths'][path][method.lower()]
        content=operation['responses']['201' if method=='POST' and path in {
            '/v1/auth/register','/v1/products','/v1/reviews','/v1/users/me/addresses',
            '/v1/cart/items','/v1/orders','/v1/merchant/payouts','/v1/merchant/documents'} else '200']['content']
        if path.endswith('/export'):
            assert set(content)=={'text/csv','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
            assert all(item['schema']['format']=='binary' for item in content.values())
        else:
            schema=content['application/json']['schema']
            assert '$ref' in schema or schema.get('type')=='array'
        for status in ['400','401','403','404','409','422','429','503']:
            assert operation['responses'][status]['content']['application/json']['schema']
    assert schemas['ProductView']['properties']['price']['pattern']==r'^-?\d+\.\d{2}$'
    callback=api.openapi['paths']['/v1/payments/webhook']['post']
    assert 'payment_id' in callback['requestBody']['content']['application/json']['schema']['required']
    assert {'X-Timestamp','X-Signature'}<={p['name'] for p in callback['parameters']}

def test_02_complete_workflow_all_35_operations(api,admin,seller,seller2):
    customer=api.customer();token=customer['token']
    with database('auth') as c:
        row=c.execute('SELECT password_hash FROM users WHERE id=%s',(customer['user']['id'],)).fetchone()
        assert row['password_hash'].startswith('$argon2id$')
        assert c.execute('SELECT street FROM user_addresses WHERE id=%s',(customer['address']['id'],)).fetchone()['street'].startswith('v1:')
    refreshed=api.request('POST','/v1/auth/refresh',json={'refresh_token':customer['refresh_token']}).json()
    api.request('POST','/v1/auth/refresh',expect=401,json={'refresh_token':customer['refresh_token']})
    api.request('GET','/v1/users/me/addresses',token)
    pending=api.merchant();mt=pending['token']
    api.request('POST','/v1/products',mt,expect=403,json={'title':'Pending','category_id':1,'price':'100.00'})
    doc=api.request('POST','/v1/merchant/documents',mt,expect=201,files={'file':('test.pdf',b'%PDF-1.7\nSynthetic KYC document','application/pdf')},data={'doc_type':'kyc'}).json()
    api.request('GET',doc['file_url'],admin)
    queue=api.request('GET','/v1/admin/merchants',admin,params={'status':'pending','limit':100}).json()
    mid=next(m['id'] for m in queue if m['user_id']==pending['user']['id'])
    api.request('POST',f'/v1/admin/merchants/{mid}/approve',admin)
    product=api.product(mt,stock=10)
    other=api.product(seller2,stock=10)
    api.request('PATCH','/v1/products/'+product['id'],seller,expect=403,json={'title':'Чужое изменение'})
    api.request('PATCH','/v1/products/'+product['id'],mt,json={'title':product['title']+' обновлён'})
    api.request('PATCH',f'/v1/admin/categories/{api.category_id}/commission',admin,json={'commission_rate':'12.00'})
    # Полнотекст/attributes должны пройти именно через ES.
    def indexed():
        r=api.request('GET','/v1/products',params={'q':product['title'],'attributes':'{"color":"black"}','category_id':api.category_id,'min_price':'90','max_price':'110','limit':100}).json()
        return r if r['search_backend']=='elasticsearch' and any(i['id']==product['id'] for i in r['items']) else False
    eventually(indexed)
    eventually(lambda:api.request('GET','/v1/products',params={'category_id':api.category_id}).json()['total']==2)
    page1=api.request('GET','/v1/products',params={'category_id':api.category_id,'limit':1,'offset':0}).json()
    page2=api.request('GET','/v1/products',params={'category_id':api.category_id,'limit':1,'offset':1}).json()
    assert len(page1['items'])==len(page2['items'])==1 and page1['items'][0]['id']!=page2['items'][0]['id']
    api.request('GET','/v1/products/'+product['id'])
    eventually(lambda:api.request('GET','/v1/products/'+product['id']).json()['cache']=='hit')
    rc=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True)
    relevant=[key for key in rc.scan_iter('catalog:*:get:*') if json.loads(rc.get(key) or '{}').get('id')==product['id']]
    assert relevant and any(0<rc.ttl(key)<=60 for key in relevant)
    item=api.request('POST','/v1/cart/items',token,expect=201,json={'product_id':product['id'],'quantity':1}).json()
    api.request('PATCH','/v1/cart/items/'+item['id'],token,json={'quantity':2})
    api.request('DELETE','/v1/cart/items/'+item['id'],token)
    assert api.request('GET','/v1/cart',token).json()['items']==[]
    api.request('POST','/v1/cart/items',token,expect=201,json={'product_id':other['id'],'quantity':1})
    order=api.checkout(customer,product).json()
    assert order['status']=='pending' and order['total_amount']=='200.00'
    assert next(i['commission_rate'] for i in order['items'] if i['product_id']==product['id'])=='12.00'
    api.request('GET','/v1/orders',token)
    api.request('PATCH',f'/v1/admin/categories/{api.category_id}/commission',admin,json={'commission_rate':'15.00'})
    assert api.request('GET','/v1/orders/'+order['id'],token).json()['items'][0]['commission_rate']=='12.00'
    namespace=uuid.uuid4().hex;secret='test-webhook-secret-'+namespace
    httpx.post('http://mock-merchant-crm:8000/control',json=dict(namespace=namespace,secret=secret,fail_first=2),headers={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}).raise_for_status()
    api.request('PUT','/v1/merchant/webhook',mt,json=dict(url='http://mock-merchant-crm:8000/webhooks/'+namespace,secret=secret))
    intent,result=api.pay(customer,order)
    assert result['status']=='succeeded'
    with database('payment') as c: assert c.execute('SELECT card_token FROM payments WHERE id=%s',(intent['id'],)).fetchone()['card_token'].startswith('v1:')
    with database('order') as c: assert set(c.execute('SELECT shipping_address FROM orders WHERE id=%s',(order['id'],)).fetchone()['shipping_address'])=={'encrypted'}
    wait_status(api,customer,order['id'],'paid')
    # Повтор и подписанный callback проходят через обязательный webhook endpoint.
    bankstate=httpx.get('http://mock-bank:8000/state',headers={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}).json()
    body=bankstate['intent:'+intent['id']]['callback'];raw=dumps(body);ts=str(int(time.time()))
    assert api.request('POST','/v1/payments/webhook',content=raw,headers={'X-Timestamp':ts,'X-Signature':sign(os.environ['BANK_SECRET'],ts,raw.encode()),'Content-Type':'application/json'}).json()['duplicate']
    rows=api.request('GET','/v1/merchant/orders',mt).json()['items']
    assert any(i['order_id']==order['id'] for i in rows) and all(i['merchant_id']==mid for i in rows)
    api.request('POST',f'/v1/merchant/orders/{order["id"]}/confirm',mt)
    assert api.request('GET','/v1/orders/'+order['id'],token).json()['status']=='paid'
    api.request('POST',f'/v1/merchant/orders/{order["id"]}/confirm',seller2)
    wait_status(api,customer,order['id'],'assembling')
    for merchant_token in [mt,seller2]:
        shipment=api.request('POST',f'/v1/merchant/orders/{order["id"]}/dispatch',merchant_token).json()
        api.request('POST','/v1/mock-logistics/'+shipment['shipment_id']+'/deliver',merchant_token)
    delivered=wait_status(api,customer,order['id'],'delivered')
    assert [h['status'] for h in delivered['history']]==['pending','paid','assembling','shipped','delivered']
    item=next(i for i in order['items'] if i['product_id']==product['id'])
    started=time.monotonic()
    review=api.request('POST','/v1/reviews',token,expect=201,json=dict(product_id=product['id'],order_item_id=item['id'],rating=5,comment='Учебный отзыв')).json()
    catalog_visibility('review_rating',started,lambda:api.request('GET','/v1/products/'+product['id']).json()['reviews_count']==1)
    rated=api.request('GET','/v1/products',params={'category_id':api.category_id,'q':product['title'],'min_rating':'5','attributes':'{"color":"black"}'}).json()
    assert rated['search_backend']=='elasticsearch' and any(p['id']==product['id'] for p in rated['items'])
    api.request('POST','/v1/reviews',token,expect=409,json=dict(product_id=product['id'],order_item_id=item['id'],rating=4))
    started=time.monotonic()
    api.request('PATCH','/v1/admin/reviews/'+review['id']+'/hide',admin)
    catalog_visibility('hidden_review_rating',started,lambda:api.request('GET','/v1/products/'+product['id']).json()['reviews_count']==0)
    assert not any(p['id']==product['id'] for p in api.request('GET','/v1/products',params={'category_id':api.category_id,'q':product['title'],'min_rating':'5'}).json()['items'])
    def balance():
        r=api.request('GET','/v1/merchant/transactions',mt,params={'status':'posted','from':(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()}).json()
        return r if r['balance']=='88.00' else False
    ledger=eventually(balance)
    assert len(ledger['items'])==2
    for fmt in ['csv','xlsx']:
        export=api.request('GET','/v1/merchant/transactions/export',mt,params={'format':fmt,'status':'posted'})
        assert 'attachment' in export.headers['Content-Disposition']
        if fmt=='csv': assert len(list(csv.DictReader(io.StringIO(export.content.decode('utf-8-sig')))))==2
        else: assert load_workbook(io.BytesIO(export.content)).active.max_row==3
    payout=api.request('POST','/v1/merchant/payouts',mt,expect=201,headers={'Idempotency-Key':str(uuid.uuid4())},json=dict(amount='80.00',iban='DEMO-KZ-12345678')).json()
    def paid_out():
        with database('payment') as c: return c.execute('SELECT status FROM payouts WHERE id=%s',(payout['id'],)).fetchone()['status']=='succeeded'
    eventually(paid_out)
    failed_order=api.checkout(customer,product).json()
    fraud_intent,fraud_result=api.pay(customer,failed_order,'mock_tok_fraud')
    assert fraud_result['status']=='blocked'
    alerts=api.request('GET','/v1/admin/fraud-alerts',admin).json()
    alert=next(a for a in alerts if a['payment_id']==fraud_intent['id'])
    api.request('PATCH','/v1/admin/fraud-alerts/'+alert['id'],admin,json={'status':'blocked'})
    api.request('PATCH','/v1/admin/users/'+customer['user']['id']+'/block',admin,json={'reason':'Учебная блокировка'})
    api.request('GET','/v1/orders',token,expect=403)
    api.request('PATCH','/v1/admin/products/'+product['id']+'/block',admin)
    api.request('GET','/v1/products/'+product['id'],expect=404)
    missing={tuple(line.split()) for line in EXPECTED.splitlines()}-api.success
    assert not missing,missing
    Path=__import__('pathlib').Path
    if Path('/app/artifacts').is_dir(): Path('/app/artifacts/api-coverage.json').write_text(json.dumps(sorted(api.success),ensure_ascii=False,indent=2))

def test_catalog_cached_empty_search_refreshes_after_index_commit(api,seller):
    title='Visibility '+uuid.uuid4().hex
    params={'category_id':api.category_id,'q':title}
    assert api.request('GET','/v1/products',params=params).json()['items']==[]
    started=time.monotonic()
    created=api.product(seller,title=title)
    def visible():
        page=api.request('GET','/v1/products',params=params).json()
        return page['search_backend']=='elasticsearch' and any(p['id']==created['id'] for p in page['items'])
    catalog_visibility('create_search_with_cached_empty_result',started,visible)
    started=time.monotonic()
    api.request('PATCH','/v1/products/'+created['id'],seller,json={'price':'120.00'})
    def updated():
        page=api.request('GET','/v1/products',params=dict(params,min_price='120.00')).json()
        return page['search_backend']=='elasticsearch' and any(p['id']==created['id'] and p['price']=='120.00' for p in page['items'])
    catalog_visibility('update_search',started,updated)

def test_signed_malformed_callback_is_422(api):
    for path,secret in [('/v1/payments/webhook','BANK_SECRET'),('/v1/logistics/webhook','LOGISTICS_SECRET')]:
        for raw in ['[]','{"payment_id":"not-a-uuid"}']:
            ts=str(int(time.time()))
            api.request('POST',path,expect=422,content=raw,headers={
                'Content-Type':'application/json','X-Timestamp':ts,
                'X-Signature':sign(os.environ[secret],ts,raw.encode())})

def test_03_security_input_and_ownership(api,admin,seller):
    a,b=api.customer(),api.customer()
    api.request('POST','/v1/auth/register',expect=422,json={'email':'admin2@example.invalid','password':'1234567890','role':'admin'})
    api.request('GET','/v1/cart',expect=401)
    api.request('GET','/v1/admin/merchants',a['token'],expect=403,headers={'X-Role':'admin'})
    product=api.product(seller,stock=20)
    api.request('PUT','/v1/merchant/webhook',seller,expect=422,json={'url':'http://169.254.169.254/metadata','secret':'synthetic-secret-1234'})
    for quantity in [0,-1,1.5]: api.request('POST','/v1/cart/items',a['token'],expect=422,json={'product_id':product['id'],'quantity':quantity})
    api.request('POST','/v1/orders',a['token'],expect=422,json={'delivery_method':'courier','address_id':a['address']['id']})
    api.request('POST','/v1/cart/items',a['token'],expect=201,json={'product_id':product['id'],'quantity':1})
    api.request('POST','/v1/orders',a['token'],expect=404,headers={'Idempotency-Key':str(uuid.uuid4())},json={'delivery_method':'courier','address_id':b['address']['id']})
    order=api.request('POST','/v1/orders',a['token'],expect=201,headers={'Idempotency-Key':str(uuid.uuid4())},json={'delivery_method':'pickup','address_id':a['address']['id']}).json()
    api.request('GET','/v1/orders/'+order['id'],b['token'],expect=403)
    api.request('POST','/v1/payments/intents',b['token'],expect=403,headers={'Idempotency-Key':str(uuid.uuid4())},json={'order_id':order['id']})
    api.request('POST','/v1/payments/intents',a['token'],expect=422,headers={'Idempotency-Key':str(uuid.uuid4())},json={'order_id':order['id'],'amount':'1.00'})
    api.request('POST','/v1/reviews',a['token'],expect=409,json=dict(product_id=product['id'],order_item_id=order['items'][0]['id'],rating=5))
    for rating in [0,6]: api.request('POST','/v1/reviews',a['token'],expect=422,json=dict(product_id=product['id'],order_item_id=order['items'][0]['id'],rating=rating))
    api.request('POST','/v1/payments/webhook',expect=401,content='{}',headers={'X-Timestamp':str(int(time.time())),'X-Signature':'forged'})
    api.request('POST','/v1/logistics/webhook',expect=401,content='{}',headers={'X-Timestamp':str(int(time.time())),'X-Signature':'forged'})
    api.request('GET','/v1/products',expect=422,params={'limit':0})
    api.request('GET','/v1/products',expect=422,params={'attributes':'[]'})
    expired=jwt.encode(dict(sub=a['user']['id'],role='customer',aud='marketplace',iss='marketplace-auth',exp=datetime.now(timezone.utc)-timedelta(seconds=10)),os.environ['JWT_SECRET'],algorithm='HS256')
    api.request('GET','/v1/orders',expired,expect=401)

def test_04_idempotency_concurrent_durable_and_payment_locks(api,seller):
    a=api.customer();product=api.product(seller,stock=20)
    api.request('POST','/v1/cart/items',a['token'],expect=201,json={'product_id':product['id'],'quantity':1})
    key=str(uuid.uuid4());body={'delivery_method':'courier','address_id':a['address']['id']}
    def checkout(_): return api.request('POST','/v1/orders',a['token'],expect=201,headers={'Idempotency-Key':key},json=body)
    with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(checkout,range(8)))
    assert len({r.json()['id'] for r in results})==1
    assert len({r.text for r in results})==1
    order=results[0].json()
    rcache=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True)
    rediskey='idem:'+fingerprint([a['user']['id'],'order','checkout',key])
    assert 86300<rcache.ttl(rediskey)<=86400
    rcache.delete(rediskey)
    assert checkout(0).json()==order
    api.request('POST','/v1/orders',a['token'],expect=409,headers={'Idempotency-Key':key},json=dict(body,delivery_method='pickup'))
    def pay(_): return api.request('POST','/v1/payments/intents',a['token'],headers={'Idempotency-Key':str(uuid.uuid4())},json={'order_id':order['id']}).json()
    with ThreadPoolExecutor(max_workers=8) as pool: intents=list(pool.map(pay,range(8)))
    assert len({i['id'] for i in intents})==1
    with ThreadPoolExecutor(max_workers=8) as pool:
        callbacks=list(pool.map(lambda _:api.request('POST',intents[0]['challenge_url'],a['token'],json={'method':'mock_alt_success'}).json(),range(8)))
    assert all(r['status']=='succeeded' for r in callbacks)
    wait_status(api,a,order['id'],'paid')
    with database('payment') as c:
        assert c.execute("SELECT count(*) n FROM payments WHERE order_id=%s AND status='succeeded'",(order['id'],)).fetchone()['n']==1
        assert c.execute('SELECT count(*) n FROM merchant_transactions WHERE payment_id=%s',(intents[0]['id'],)).fetchone()['n']==2
    external=httpx.get('http://mock-bank:8000/state',headers={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}).json()
    assert external['intent:'+intents[0]['id']]['charges']==1
    assert external['intent:'+intents[0]['id']]['callback']['card_token']=='mock_alt_success'
    body=external['intent:'+intents[0]['id']]['callback']
    for modified in [dict(body,amount='1.00'),dict(body,rrn='WRONG')]:
        raw=dumps(modified);ts=str(int(time.time()))
        api.request('POST','/v1/payments/webhook',expect=409,content=raw,headers={'X-Timestamp':ts,'X-Signature':sign(os.environ['BANK_SECRET'],ts,raw.encode())})
    modified=dict(body,payment_id=str(uuid.uuid4()));raw=dumps(modified);ts=str(int(time.time()))
    api.request('POST','/v1/payments/webhook',expect=404,content=raw,headers={'X-Timestamp':ts,'X-Signature':sign(os.environ['BANK_SECRET'],ts,raw.encode())})

def test_05_flash_sale_100_concurrent_real_checkouts(api,seller):
    product=api.product(seller,stock=50)
    with ThreadPoolExecutor(max_workers=4) as pool: customers=list(pool.map(lambda _:api.customer(),range(100)))
    with ThreadPoolExecutor(max_workers=16) as pool:
        list(pool.map(lambda a:api.request('POST','/v1/cart/items',a['token'],expect=201,json=dict(product_id=product['id'],quantity=1)),customers))
    import threading
    barrier=threading.Barrier(100)
    def attempt(a):
        barrier.wait(timeout=20)
        return api.request('POST','/v1/orders',a['token'],expect=None,headers={'Idempotency-Key':str(uuid.uuid4())},json={'delivery_method':'courier','address_id':a['address']['id']})
    with ThreadPoolExecutor(max_workers=100) as pool: responses=list(pool.map(attempt,customers))
    codes=[r.status_code for r in responses]
    assert codes.count(201)==50 and codes.count(409)==50,({c:codes.count(c) for c in set(codes)},[r.json().get('detail') for r in responses if r.status_code>=500])
    with database('inventory') as c:
        row=c.execute('SELECT * FROM inventory WHERE product_id=%s',(product['id'],)).fetchone()
        assert row['stock_quantity']==row['reserved_quantity']==50
    from pathlib import Path
    if Path('/app/artifacts').is_dir():
        Path('/app/artifacts/flash-summary.json').write_text(json.dumps(dict(concurrent_requests=100,status_counts={str(c):codes.count(c) for c in set(codes)},stock_quantity=row['stock_quantity'],reserved_quantity=row['reserved_quantity'],oversell=False),indent=2))
    api.request('PUT','/v1/merchant/inventory/'+product['id'],seller,expect=409,json={'stock_quantity':49})

def test_06_expiry_late_payment_refund_and_redis_rebuild(api,seller):
    customer=api.customer();product=api.product(seller,stock=3)
    order=api.checkout(customer,product).json()
    intent=api.request('POST','/v1/payments/intents',customer['token'],headers={'Idempotency-Key':str(uuid.uuid4())},json={'order_id':order['id']}).json()
    with database('inventory','migrator') as c:
        c.execute("UPDATE inventory_reservations SET expires_at=now()-interval '1 second' WHERE order_id=%s",(order['id'],))
    def released():
        with database('inventory') as c: return c.execute('SELECT reserved_quantity FROM inventory WHERE product_id=%s',(product['id'],)).fetchone()['reserved_quantity']==0
    eventually(released)
    api.request('POST',intent['challenge_url'],customer['token'],json={'method':'mock_tok_success'})
    wait_status(api,customer,order['id'],'refunded')
    external=httpx.get('http://mock-bank:8000/state',headers={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}).json()
    assert external['intent:'+intent['id']]['refunds']==1
    cache=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True)
    cache.delete('product:'+product['id']+':stock')
    eventually(lambda:cache.get('product:'+product['id']+':stock')=='3')
    with database('payment') as c:
        assert c.execute('SELECT sum(amount) balance FROM merchant_transactions WHERE payment_id=%s',(intent['id'],)).fetchone()['balance']==0

def test_07_audit_trace_and_outbox_replay(api,seller):
    tid=str(uuid.uuid4())
    product=api.request('POST','/v1/products',seller,expect=201,headers={'Trace-ID':tid},json={'title':'Trace '+uuid.uuid4().hex,'category_id':1,'price':'120.00'}).json()
    def logs():
        with database('audit') as c: return c.execute('SELECT * FROM audit_logs WHERE trace_id=%s',(tid,)).fetchall()
    entries=eventually(logs)
    assert any(e['service']=='catalog' for e in entries)
    with database('catalog','migrator') as c:
        e=c.execute("SELECT * FROM outbox_events WHERE aggregate_id=%s AND event_type='catalog.changed'",(product['id'],)).fetchone()
        c.execute('UPDATE outbox_events SET published=false WHERE id=%s',(e['id'],))
    time.sleep(3)
    with database('audit') as c: assert c.execute('SELECT count(*) n FROM audit_logs WHERE id=%s',(e['id'],)).fetchone()['n']==1
    with database('catalog') as c: assert c.execute('SELECT count(*) n FROM processed_events WHERE event_id=%s',(e['id'],)).fetchone()['n']==1

def test_08_partial_checkout_compensation_and_failed_payment(api,seller):
    customer=api.customer();first=api.product(seller,stock=2);second=api.product(seller,stock=0)
    for product in [first,second]: api.request('POST','/v1/cart/items',customer['token'],expect=201,json={'product_id':product['id'],'quantity':1})
    ordered=api.request('GET','/v1/cart',customer['token']).json()['items']
    first={'id':ordered[0]['product_id']}
    api.request('PUT','/v1/merchant/inventory/'+first['id'],seller,json={'stock_quantity':2})
    api.request('PUT','/v1/merchant/inventory/'+ordered[1]['product_id'],seller,json={'stock_quantity':0})
    api.request('POST','/v1/orders',customer['token'],expect=409,headers={'Idempotency-Key':str(uuid.uuid4())},json={'delivery_method':'courier','address_id':customer['address']['id']})
    assert len(api.request('GET','/v1/cart',customer['token']).json()['items'])==2
    with database('inventory') as c:
        assert c.execute('SELECT reserved_quantity FROM inventory WHERE product_id=%s',(first['id'],)).fetchone()['reserved_quantity']==0
        assert c.execute("SELECT 1 FROM inventory_reservations r JOIN inventory i ON i.id=r.inventory_id WHERE i.product_id=%s AND r.status='released'",(first['id'],)).fetchone()
    for item in api.request('GET','/v1/cart',customer['token']).json()['items']: api.request('DELETE','/v1/cart/items/'+item['id'],customer['token'])
    order=api.checkout(customer,first).json();intent,result=api.pay(customer,order,'mock_tok_fail')
    assert result['status']=='failed'
    wait_status(api,customer,order['id'],'failed')
    with database('inventory') as c: assert c.execute('SELECT reserved_quantity FROM inventory WHERE product_id=%s',(first['id'],)).fetchone()['reserved_quantity']==0
