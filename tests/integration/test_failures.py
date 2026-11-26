from concurrent.futures import ThreadPoolExecutor
import os
import socket
import ssl
import time
import uuid
from decimal import Decimal
import httpx
from pymongo import MongoClient
import redis
from shared.core import dumps,sign,fingerprint
from tests.integration.conftest import database,eventually
from tests.integration.test_api import wait_status

def test_tls13_only():
    ctx=ssl._create_unverified_context()
    with socket.create_connection(('gateway',8443),timeout=3) as sock:
        with ctx.wrap_socket(sock,server_hostname='gateway') as tls: assert tls.version()=='TLSv1.3'
    ctx.maximum_version=ssl.TLSVersion.TLSv1_2
    import pytest
    with pytest.raises(ssl.SSLError):
        with socket.create_connection(('gateway',8443),timeout=3) as sock: ctx.wrap_socket(sock,server_hostname='gateway')

def test_webhook_retry_and_max_attempts_persisted_mongo(api,seller):
    # Новый изолированный merchant, чтобы не менять webhook demo продавца.
    from tests.integration.conftest import PASSWORD
    admin=api.login('admin@demo.local','Demo-Password-2026!')['access_token']
    merchant=api.merchant();mt=merchant['token']
    api.request('POST','/v1/merchant/documents',mt,expect=201,files={'file':('kyc.pdf',b'%PDF-1.7 test','application/pdf')},data={'doc_type':'kyc'})
    queue=api.request('GET','/v1/admin/merchants',admin,params={'limit':100}).json()
    mid=next(m['id'] for m in queue if m['user_id']==merchant['user']['id'])
    api.request('POST','/v1/admin/merchants/'+mid+'/approve',admin)
    product=api.product(mt,stock=3)
    mongo=MongoClient(os.environ['MONGO_URL'],tz_aware=True)
    headers={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}
    for always_fail in [False,True]:
        namespace=uuid.uuid4().hex;secret='webhook-test-'+namespace
        httpx.post('http://mock-merchant-crm:8000/control',headers=headers,json=dict(namespace=namespace,secret=secret,fail_first=2,always_fail=always_fail)).raise_for_status()
        api.request('PUT','/v1/merchant/webhook',mt,json=dict(url='http://mock-merchant-crm:8000/webhooks/'+namespace,secret=secret))
        customer=api.customer();order=api.checkout(customer,product).json();intent,result=api.pay(customer,order)
        expected='exhausted' if always_fail else 'delivered'
        def delivered(): return mongo.notification.deliveries.find_one({'merchant_id':mid,'payload.order_id':order['id'],'status':expected})
        task=eventually(delivered,timeout=45)
        assert task['attempt']==(10 if always_fail else 3)
        assert task['history'][0]['response_code']==503
        if not always_fail: assert task['history'][-1]['response_code']==200
        attempts=task['attempt'];time.sleep(1)
        assert mongo.notification.deliveries.find_one({'_id':task['_id']})['attempt']==attempts
        assert 'secret' not in task and secret not in str(task)
    mongo.close()

def test_rate_limit_token_bucket_and_sliding_window(api):
    customer=api.customer();token=customer['token']
    token2=api.login(customer['email'])['access_token']
    cache=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True)
    # Меняем только лимит своего уникального fixture actor, не чужие ключи.
    ip=socket.gethostbyname(socket.gethostname())
    subject=fingerprint([ip,customer['user']['id']])
    key='rate:bucket:'+subject
    api.request('GET','/v1/cart',token)
    assert cache.exists(key)
    cache.hset(key,mapping={'tokens':'0','time':str(time.time()+60)})
    limited=api.request('GET','/v1/cart',token,expect=429)
    assert int(limited.headers['Retry-After'])>0
    cache.delete(key)
    key='rate:window:'+subject
    cache.zadd(key,{str(i):time.time() for i in range(int(os.environ.get('SENSITIVE_LIMIT','1000')))})
    api.request('GET','/v1/cart',token2,expect=429)
    cache.delete(key)

def test_payout_concurrency_and_failed_reversal(api,admin):
    merchant=api.merchant();mt=merchant['token']
    api.request('POST','/v1/merchant/documents',mt,expect=201,files={'file':('kyc.pdf',b'%PDF-1.7 test','application/pdf')},data={'doc_type':'kyc'})
    mid=next(m['id'] for m in api.request('GET','/v1/admin/merchants',admin,params={'limit':100}).json() if m['user_id']==merchant['user']['id'])
    api.request('POST','/v1/admin/merchants/'+mid+'/approve',admin)
    product=api.product(mt,stock=2);customer=api.customer();order=api.checkout(customer,product).json();api.pay(customer,order)
    wait_status(api,customer,order['id'],'paid')
    available=Decimal('100.00')-Decimal(order['items'][0]['commission_rate'])
    eventually(lambda:Decimal(api.request('GET','/v1/merchant/transactions',mt).json()['balance'])==available)
    def withdraw(_): return api.request('POST','/v1/merchant/payouts',mt,expect=None,headers={'Idempotency-Key':str(uuid.uuid4())},json={'amount':str(available-5),'iban':'DEMO-KZ-12345678'})
    with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(withdraw,range(8)))
    assert [r.status_code for r in results].count(201)==1
    assert [r.status_code for r in results].count(409)==7
    failed=api.request('POST','/v1/merchant/payouts',mt,expect=201,headers={'Idempotency-Key':str(uuid.uuid4())},json={'amount':'5.00','iban':'DEMO-KZ-1234FAIL'}).json()
    def check():
        with database('payment') as c: return c.execute('SELECT status FROM payouts WHERE id=%s',(failed['id'],)).fetchone()['status']=='failed'
    eventually(check)
    assert api.request('GET','/v1/merchant/transactions',mt).json()['balance']=='5.00'

def test_bank_circuit_breaker_fail_delay_recover(api,seller):
    headers={'X-Demo-Control-Key':os.environ['DEMO_CONTROL_KEY']}
    customer=api.customer();product=api.product(seller,stock=2);order=api.checkout(customer,product).json()
    httpx.post('http://mock-bank:8000/control',headers=headers,json={'mode':'delay','delay':3}).raise_for_status()
    key=str(uuid.uuid4())
    try:
        failures=[]
        for _ in range(6):
            start=time.monotonic()
            r=api.request('POST','/v1/payments/intents',customer['token'],expect=None,headers={'Idempotency-Key':key},json={'order_id':order['id']})
            failures.append((r.status_code,time.monotonic()-start))
        assert all(code==503 and elapsed<10 for code,elapsed in failures),failures
        assert failures[-1][1]<1,failures
    finally:
        httpx.post('http://mock-bank:8000/control',headers=headers,json={'mode':'ok'}).raise_for_status()
    time.sleep(6)
    api.request('POST','/v1/payments/intents',customer['token'],headers={'Idempotency-Key':key},json={'order_id':order['id']})

def test_blocked_archived_checkout_and_cache_invalidation(api,admin,seller):
    customer=api.customer();product=api.product(seller,stock=5)
    api.request('GET','/v1/products/'+product['id'])
    api.request('PATCH','/v1/products/'+product['id'],seller,json={'status':'archived'})
    api.request('GET','/v1/products/'+product['id'],expect=404)
    api.request('POST','/v1/cart/items',customer['token'],expect=404,json={'product_id':product['id'],'quantity':1})
    api.request('PATCH','/v1/products/'+product['id'],seller,json={'status':'active'})
    api.request('POST','/v1/cart/items',customer['token'],expect=201,json={'product_id':product['id'],'quantity':1})
    api.request('PATCH','/v1/admin/products/'+product['id']+'/block',admin)
    api.request('POST','/v1/orders',customer['token'],expect=404,headers={'Idempotency-Key':str(uuid.uuid4())},json={'delivery_method':'courier','address_id':customer['address']['id']})
    assert len(api.request('GET','/v1/cart',customer['token']).json()['items'])==1
