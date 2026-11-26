from datetime import datetime, timedelta, timezone
import os
import httpx
from pymongo import MongoClient, ReturnDocument
from shared.core import Context, dumps, now, sign, uid
from shared.rpc import call

client=MongoClient(os.environ['MONGO_URL'],serverSelectionTimeoutMS=3000,tz_aware=True)
collection=client.notification.deliveries
collection.create_index([('event_id',1),('merchant_id',1),('subscription_id',1)],unique=True)
collection.create_index([('status',1),('next_attempt_at',1)])

def consume(e):
    if e['event_type']!='payment.succeeded': return
    ctx=Context(trace_id=e['trace_id'])
    for mid in e['payload']['merchant_ids']:
        subscriptions=call('merchant','webhook_for',{'merchant_id':mid},ctx)
        # Каждый мерчант получает только свои позиции.
        payload=dict(event_id=e['event_id'],order_id=e['payload']['order_id'],merchant_id=mid,items=[i for i in e['payload']['items'] if i['merchant_id']==mid])
        for sub in subscriptions:
            collection.update_one(dict(event_id=e['event_id'],merchant_id=mid,subscription_id=sub['id']),{'$setOnInsert':dict(trace_id=e['trace_id'],url=sub['url'],payload=payload,attempt=0,status='pending',response_code=None,next_attempt_at=now(),created_at=now(),updated_at=now(),history=[])},upsert=True)

def tick():
    current=now()
    # Истёкшая lease после crash снова становится доступна.
    task=collection.find_one_and_update({'$or':[{'status':{'$in':['pending','retry']},'next_attempt_at':{'$lte':current}},{'status':'processing','lease_until':{'$lt':current}}]}, {'$set':{'status':'processing','lease_until':current+timedelta(seconds=15),'updated_at':current}},return_document=ReturnDocument.AFTER)
    if not task: return
    attempts=int(os.environ.get('WEBHOOK_MAX_ATTEMPTS','10'))
    window=int(os.environ.get('WEBHOOK_WINDOW_SECONDS','86400'))
    if task['attempt']>=attempts or current-task['created_at']>=timedelta(seconds=window):
        collection.update_one({'_id':task['_id']},{'$set':{'status':'exhausted','updated_at':current}})
        return
    subs=call('merchant','webhook_for',{'merchant_id':task['merchant_id']},Context(trace_id=task['trace_id']))
    sub=next((s for s in subs if s['id']==task['subscription_id']),None)
    if not sub:
        collection.update_one({'_id':task['_id']},{'$set':{'status':'cancelled','updated_at':current}})
        return
    attempt=task['attempt']+1
    collection.update_one({'_id':task['_id']},{'$set':{'attempt':attempt}})
    body=dumps(task['payload']).encode()
    timestamp=str(int(current.timestamp()))
    code=None
    try:
        reply=httpx.post(task['url'],content=body,headers={'Content-Type':'application/json','X-Timestamp':timestamp,'X-Signature':sign(sub['secret'],timestamp,body),'Trace-ID':task['trace_id'],'X-Event-ID':task['event_id']},timeout=3,follow_redirects=False)
        code=reply.status_code
    except httpx.HTTPError: pass
    delay=float(os.environ.get('WEBHOOK_BACKOFF_SECONDS','169'))*2**(attempt-1)
    status='delivered' if code==200 else ('exhausted' if attempt>=attempts else 'retry')
    collection.update_one({'_id':task['_id']},{'$set':dict(status=status,response_code=code,next_attempt_at=now()+timedelta(seconds=delay),updated_at=now()),'$push':{'history':dict(attempt=attempt,response_code=code,at=now())}})
