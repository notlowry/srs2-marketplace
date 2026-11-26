"""Три независимых внешних mock-процесса. Каждый владеет своим volume."""
from contextlib import contextmanager
import json
import os
import sqlite3
import time
import uuid
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
import uvicorn
from shared.core import Error, dumps, fingerprint, require, sign, uid, verify

SERVICE=os.environ['SERVICE']
app=FastAPI(title='Внешний '+SERVICE)

@contextmanager
def store():
    with sqlite3.connect('/data/mock.sqlite',timeout=5) as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        c.execute('BEGIN IMMEDIATE')
        yield c

def get(c,key,default=None):
    row=c.execute('SELECT value FROM state WHERE key=?',(key,)).fetchone()
    return json.loads(row[0]) if row else default

def put(c,key,value):
    c.execute('INSERT INTO state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,dumps(value)))

def internal(key): require(key==os.environ['INTERNAL_API_KEY'],401,'Неверный service key')
def control(key): require(key==os.environ['DEMO_CONTROL_KEY'],401,'Неверный demo control key')

@app.exception_handler(Error)
async def error(req,e): return JSONResponse({'detail':e.message},status_code=e.status)

@app.get('/health')
def health():
    with store() as c: c.execute('SELECT 1')
    return {'status':'ok'}

@app.post('/control')
def configure(p:dict,x_demo_control_key:str=Header('')):
    control(x_demo_control_key)
    allowed={'mode','delay'} if SERVICE=='mock_bank' else {'namespace','secret','fail_first','always_fail'}
    require(set(p)<=allowed,422,'Неизвестные поля control')
    if SERVICE=='mock_bank':
        require(p.get('mode','ok') in ('ok','fail','delay'),422,'Неверный режим')
        require(0<=p.get('delay',3)<=5,422,'Задержка 0–5 секунд')
    with store() as c: put(c,'control' if SERVICE=='mock_bank' else 'control:'+p['namespace'],p)
    return {'configured':True}

@app.get('/state')
def state(x_demo_control_key:str=Header('')):
    control(x_demo_control_key)
    with store() as c:
        # Тестам нужны счётчики внешних операций, секреты control не возвращаются.
        return {k:json.loads(v) for k,v in c.execute("SELECT key,value FROM state WHERE key NOT LIKE 'control%'").fetchall()}

if SERVICE=='mock_bank':
    def bank_mode():
        with store() as c: mode=get(c,'control',{})
        if mode.get('mode')=='delay': time.sleep(mode.get('delay',3))
        require(mode.get('mode')!='fail',503,'Банк недоступен')

    @app.post('/intents')
    def intent(p:dict,x_api_key:str=Header('')):
        internal(x_api_key)
        bank_mode()
        require(set(p)=={'payment_id','order_id','amount','currency'},422,'Неверная схема intent')
        with store() as c:
            previous=get(c,'intent:'+p['payment_id'])
            if previous:
                require(all(previous[k]==v for k,v in p.items()),409,'Идемпотентность банка: конфликт')
                return {'id':p['payment_id'],'status':previous['status']}
            active=get(c,'active:'+p['order_id'])
            if active:
                old=get(c,'intent:'+active)
                require(old['status'] in ('failed','refunded'),409,'Для заказа уже существует активный платёж')
            put(c,'intent:'+p['payment_id'],dict(p,status='requires_action',charges=0,refunds=0))
            put(c,'active:'+p['order_id'],p['payment_id'])
        return {'id':p['payment_id'],'status':'requires_action'}

    @app.post('/challenges/{id}/confirm')
    def confirm(id:str,p:dict,x_api_key:str=Header('')):
        internal(x_api_key)
        require(set(p)=={'method'},422,'Ожидается только synthetic method')
        require(p['method'] in ['mock_tok_success','mock_alt_success','mock_tok_fail','mock_tok_fraud'],422,'PAN/CVV запрещены; только synthetic token')
        with store() as c:
            intent=get(c,'intent:'+id)
            require(intent,404,'Challenge не найден')
            if intent.get('callback'):
                body=intent['callback']
            else:
                status='failed' if p['method'] in ('mock_tok_fail','mock_tok_fraud') else 'succeeded'
                body=dict(event_id=uid(),payment_id=id,order_id=intent['order_id'],amount=intent['amount'],currency=intent['currency'],rrn='MOCK-'+id,status=status,card_token=p['method'],last4='0000',failure_reason='fraud_rule' if p['method']=='mock_tok_fraud' else ('declined' if status=='failed' else None))
                intent.update(status=status,charges=1 if status=='succeeded' else 0,callback=body)
                put(c,'intent:'+id,intent)
            raw=dumps(body)
            ts=str(int(time.time()))
            return dict(raw=raw,timestamp=ts,signature=sign(os.environ['BANK_SECRET'],ts,raw.encode()))

    @app.post('/refunds')
    def refund(p:dict,x_api_key:str=Header('')):
        internal(x_api_key)
        bank_mode()
        with store() as c:
            intent=get(c,'intent:'+p['payment_id'])
            require(intent and intent['order_id']==p['order_id'],404,'Платёж не найден')
            require(intent['status'] in ('succeeded','refunded'),409,'Нет успешного платежа')
            intent.update(status='refunded',refunds=1)
            put(c,'intent:'+p['payment_id'],intent)
        return {'status':'refunded'}

    @app.post('/payouts')
    def payout(p:dict,x_api_key:str=Header('')):
        internal(x_api_key)
        bank_mode()
        with store() as c:
            existing=get(c,'payout:'+p['id'])
            if existing:
                require(existing['fingerprint']==fingerprint(p),409,'Конфликт payout')
                return {'status':existing['status']}
            status='failed' if p['iban'].endswith('FAIL') else 'succeeded'
            put(c,'payout:'+p['id'],dict(status=status,fingerprint=fingerprint(p),transfers=1 if status=='succeeded' else 0))
        return {'status':status}

elif SERVICE=='mock_crm':
    @app.post('/webhooks/{namespace}')
    async def webhook(namespace:str,request:Request):
        raw=await request.body()
        with store() as c:
            cfg=get(c,'control:'+namespace)
            require(cfg,404,'CRM subscription не настроена')
            verify(cfg['secret'],request.headers.get('X-Timestamp'),raw,request.headers.get('X-Signature'))
            body=json.loads(raw)
            key='received:'+namespace+':'+body['event_id']
            previous=get(c,key,{'attempts':0,'accepted':False,'trace_id':request.headers.get('Trace-ID')})
            previous['attempts']+=1
            code=503 if cfg.get('always_fail') or previous['attempts']<=cfg.get('fail_first',0) else 200
            if code==200: previous['accepted']=True
            put(c,key,previous)
        return JSONResponse({'accepted':code==200},status_code=code)

elif SERVICE=='mock_logistics':
    @app.post('/shipments')
    def shipment(p:dict,x_api_key:str=Header('')):
        internal(x_api_key)
        with store() as c:
            previous=get(c,'shipment:'+p['id'])
            require(not previous or all(previous[k]==v for k,v in p.items()),409,'Конфликт shipment')
            if not previous: put(c,'shipment:'+p['id'],dict(p,status='shipped'))
        return {'status':'shipped'}

    @app.post('/deliver/{id}')
    def delivery(id:str,x_api_key:str=Header('')):
        internal(x_api_key)
        with store() as c:
            shipment=get(c,'shipment:'+id)
            require(shipment,404,'Shipment не найден')
            body=shipment.get('callback') or dict(event_id=uid(),shipment_id=id,order_id=shipment['order_id'],merchant_id=shipment['merchant_id'])
            shipment.update(callback=body,status='delivered')
            put(c,'shipment:'+id,shipment)
        raw=dumps(body)
        ts=str(int(time.time()))
        return dict(raw=raw,timestamp=ts,signature=sign(os.environ['LOGISTICS_SECRET'],ts,raw.encode()))

if __name__=='__main__': uvicorn.run(app,host='0.0.0.0',port=8000,access_log=False)
