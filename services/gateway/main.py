import csv
from datetime import datetime
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import ssl
import time
from typing import Annotated, Literal
from uuid import UUID
import httpx
import jwt
from fastapi import FastAPI, Depends, File, Form, Header, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from openpyxl import Workbook
import redis
import uvicorn
from shared.core import Context, Error, clean, decrypt, dumps, encrypt, fingerprint, record, require, trace, uid
from shared.rpc import call
from shared.callbacks import BankCallback, LogisticsCallback, callback_docs
from services.gateway.schemas import *
from services.gateway.responses import ContractRoute, EXPORT_RESPONSES

app=FastAPI(title='СРС2 — онлайн-маркетплейс',version='1.0.0',description='HTTPS REST → отдельные gRPC микросервисы. Денежные суммы — строки. Для демо используются только synthetic payment tokens.')
app.router.route_class=ContractRoute
bearer=HTTPBearer(auto_error=False)
cache=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True,socket_timeout=3)
BUCKET="""local t=redis.call('HMGET',KEYS[1],'tokens','time');local n=tonumber(ARGV[1]);local cap=tonumber(ARGV[2]);local rate=tonumber(ARGV[3]);local tokens=math.min(cap,(tonumber(t[1]) or cap)+math.max(0,n-(tonumber(t[2]) or n))*rate);local ok=0;if tokens>=1 then tokens=tokens-1;ok=1 end;redis.call('HSET',KEYS[1],'tokens',tokens,'time',n);redis.call('EXPIRE',KEYS[1],3600);return ok"""
WINDOW="""local n=tonumber(ARGV[1]);redis.call('ZREMRANGEBYSCORE',KEYS[1],'-inf',n-60);local count=redis.call('ZCARD',KEYS[1]);if count>=tonumber(ARGV[2]) then return 0 end;redis.call('ZADD',KEYS[1],n,ARGV[3]);redis.call('EXPIRE',KEYS[1],60);return 1"""

@app.on_event('startup')
async def threads():
    import anyio
    anyio.to_thread.current_default_thread_limiter().total_tokens=128

@app.exception_handler(Error)
async def error(request,e): return JSONResponse({'detail':e.message,'trace_id':getattr(request.state,'trace_id',None)},status_code=e.status)

@app.middleware('http')
async def tracing(request,call_next):
    try:
        tid=request.headers.get('Trace-ID') or uid()
        UUID(tid)
    except ValueError: return JSONResponse({'detail':'Trace-ID должен быть UUID'},status_code=400)
    request.state.trace_id=tid
    marker=trace.set(tid)
    started=time.monotonic()
    try:
        if request.url.path.startswith('/v1/'):
            # Стабильный actor scope; новый/поддельный JWT не создаёт новый anon лимит.
            actor='anonymous'
            authorization=request.headers.get('Authorization','')
            if authorization.startswith('Bearer ') and not request.url.path.startswith('/v1/auth/'):
                try:
                    claims=jwt.decode(authorization[7:],os.environ['JWT_SECRET'],algorithms=['HS256'],audience='marketplace',issuer='marketplace-auth')
                    actor=claims['sub']
                except jwt.InvalidTokenError: pass
            subject=fingerprint([request.client.host,actor])
            # Синхронный Redis вынесен из event loop.
            import anyio
            ok=await anyio.to_thread.run_sync(lambda:cache.eval(BUCKET,1,'rate:bucket:'+subject,time.time(),os.environ.get('RATE_CAPACITY','2000'),os.environ.get('RATE_REFILL','1000')))
            if ok and (request.url.path.startswith('/v1/auth/') or request.url.path.startswith('/v1/cart')):
                ok=await anyio.to_thread.run_sync(lambda:cache.eval(WINDOW,1,'rate:window:'+subject,time.time(),os.environ.get('SENSITIVE_LIMIT','1000'),uid()))
            if not ok: return JSONResponse({'detail':'Лимит запросов превышен','trace_id':tid},status_code=429,headers={'Retry-After':'60'})
        response=await call_next(request)
        response.headers['Trace-ID']=tid
        record('http_request',method=request.method,path=request.url.path,status=response.status_code,duration_ms=round((time.monotonic()-started)*1000,2))
        return response
    except redis.RedisError:
        return JSONResponse({'detail':'Redis временно недоступен','trace_id':tid},status_code=503)
    finally: trace.reset(marker)

def public(request:Request): return Context(trace_id=request.state.trace_id,key=request.headers.get('Idempotency-Key',''),caller='gateway')

def authenticated(request:Request,credentials:HTTPAuthorizationCredentials|None=Depends(bearer)):
    require(credentials is not None,401,'Требуется Bearer access token')
    ctx=public(request)
    ctx.token=credentials.credentials
    user=call('auth','validate',{},ctx)
    ctx.actor={'sub':user['id'],'role':user['role']}
    return ctx

Auth=Annotated[Context,Depends(authenticated)]
Public=Annotated[Context,Depends(public)]

def invoke(service,op,p,ctx,status=200):
    return JSONResponse(clean(call(service,op,p,ctx)),status_code=status)

def idempotent(service,op,p,ctx,status):
    require(ctx.key and len(ctx.key)<=200,422,'Нужен Idempotency-Key длиной 1–200')
    key='idem:'+fingerprint([ctx.identity(),service,op,ctx.key])
    fp=fingerprint(p)
    def cached():
        value=cache.get(key)
        if not value: return None
        saved=json.loads(decrypt(value))
        require(saved['fingerprint']==fp,409,'Ключ использован с другим запросом')
        return JSONResponse(saved['body'],status_code=saved['status'],headers={'X-Idempotency-Replay':'true'})
    result=cached()
    if result: return result
    try:
        with cache.lock(key+':lock',timeout=20,blocking_timeout=9):
            result=cached()
            if result: return result
            body=clean(call(service,op,p,ctx))
            cache.setex(key,86400,encrypt(dumps(dict(fingerprint=fp,status=status,body=body))))
            return JSONResponse(body,status_code=status)
    except redis.exceptions.LockError: raise Error(409,'Запрос ещё обрабатывается')

@app.get('/health',include_in_schema=False)
def health():
    cache.ping()
    return {'status':'ok'}

@app.post('/v1/auth/register',status_code=201,tags=['Auth'])
def register(p:Register,ctx:Public): return invoke('auth','register',p.model_dump(mode='json'),ctx,201)
@app.post('/v1/auth/login',tags=['Auth'])
def login(p:Login,ctx:Public): return invoke('auth','login',p.model_dump(),ctx)
@app.post('/v1/auth/refresh',tags=['Auth'])
def refresh(p:Refresh,ctx:Public): return invoke('auth','refresh',p.model_dump(),ctx)

@app.get('/v1/products',tags=['Catalog'])
def products(ctx:Public,category_id:int|None=Query(None,gt=0),min_price:Decimal|None=Query(None,ge=0),max_price:Decimal|None=Query(None,ge=0),min_rating:Decimal|None=Query(None,ge=0,le=5),q:str|None=Query(None,max_length=200),attributes:str='{}',limit:int=Query(20,ge=1,le=100),offset:int=Query(0,ge=0)):
    try: attrs=json.loads(attributes)
    except ValueError: raise Error(422,'attributes — JSON object строка→строка')
    require(isinstance(attrs,dict) and len(attrs)<=30 and all(isinstance(k,str) and isinstance(v,str) for k,v in attrs.items()),422,'attributes — JSON object строка→строка')
    require(min_price is None or max_price is None or min_price<=max_price,422,'Неверный диапазон цены')
    return invoke('catalog','list',clean(dict(category_id=category_id,min_price=min_price,max_price=max_price,min_rating=min_rating,q=q,attributes=attrs,limit=limit,offset=offset)),ctx)
@app.get('/v1/products/{id}',tags=['Catalog'])
def product_get(id:UUID,ctx:Public): return invoke('catalog','get',{'id':str(id)},ctx)
@app.post('/v1/products',status_code=201,tags=['Catalog'])
def product_create(p:Product,ctx:Auth): return invoke('catalog','create',p.model_dump(mode='json'),ctx,201)
@app.patch('/v1/products/{id}',tags=['Catalog'])
def product_patch(id:UUID,p:ProductPatch,ctx:Auth): return invoke('catalog','patch',dict(p.model_dump(mode='json',exclude_unset=True),id=str(id)),ctx)
@app.post('/v1/reviews',status_code=201,tags=['Catalog'])
def review(p:Review,ctx:Auth): return invoke('catalog','review',p.model_dump(mode='json'),ctx,201)

@app.get('/v1/cart',tags=['Orders'])
def cart_get(ctx:Auth): return invoke('order','cart',{},ctx)
@app.post('/v1/users/me/addresses',status_code=201,tags=['Auth'])
def address_add(p:Address,ctx:Auth): return invoke('auth','add_address',p.model_dump(),ctx,201)
@app.get('/v1/users/me/addresses',tags=['Auth'])
def addresses(ctx:Auth): return invoke('auth','addresses',{},ctx)
@app.post('/v1/cart/items',status_code=201,tags=['Orders'])
def cart_add(p:CartItem,ctx:Auth): return invoke('order','add_item',p.model_dump(mode='json'),ctx,201)
@app.patch('/v1/cart/items/{id}',tags=['Orders'])
def cart_patch(id:UUID,p:Quantity,ctx:Auth): return invoke('order','patch_item',dict(p.model_dump(),id=str(id)),ctx)
@app.delete('/v1/cart/items/{id}',tags=['Orders'])
def cart_delete(id:UUID,ctx:Auth): return invoke('order','delete_item',{'id':str(id)},ctx)
@app.post('/v1/orders',status_code=201,tags=['Orders'])
def checkout(p:Checkout,ctx:Auth,idempotency_key:str=Header(alias='Idempotency-Key',min_length=1,max_length=200)):
    return idempotent('order','checkout',p.model_dump(mode='json'),ctx,201)
@app.get('/v1/orders',tags=['Orders'])
def orders(ctx:Auth,limit:int=Query(20,ge=1,le=100),offset:int=Query(0,ge=0)): return invoke('order','orders',dict(limit=limit,offset=offset),ctx)
@app.get('/v1/orders/{id}',tags=['Orders'])
def order_get(id:UUID,ctx:Auth): return invoke('order','get',{'id':str(id)},ctx)

@app.post('/v1/payments/intents',tags=['Payments'])
def intent(p:Intent,ctx:Auth,idempotency_key:str=Header(alias='Idempotency-Key',min_length=1,max_length=200)):
    return idempotent('payment','intent',p.model_dump(mode='json'),ctx,200)
@app.post('/v1/payments/webhook',tags=['Payments'],openapi_extra=callback_docs(BankCallback))
async def payment_webhook(request:Request,ctx:Public):
    raw=(await request.body()).decode()
    require(len(raw)<=20000,413,'Callback слишком большой')
    import anyio
    p=dict(raw=raw,timestamp=request.headers.get('X-Timestamp',''),signature=request.headers.get('X-Signature',''))
    return await anyio.to_thread.run_sync(lambda:invoke('payment','webhook',p,ctx))

@app.put('/v1/merchant/inventory/{product_id}',tags=['Merchant'])
def stock(product_id:UUID,p:Stock,ctx:Auth): return invoke('inventory','set',dict(p.model_dump(),product_id=str(product_id)),ctx)
@app.post('/v1/merchant/orders/{id}/confirm',tags=['Merchant'])
def confirm(id:UUID,ctx:Auth): return invoke('order','confirm',{'id':str(id)},ctx)
@app.get('/v1/merchant/transactions',tags=['Merchant'])
def transactions(ctx:Auth,from_:datetime|None=Query(None,alias='from'),to:datetime|None=None,status:Literal['posted','pending','failed']|None=None,limit:int=Query(1000,ge=1,le=1000),offset:int=Query(0,ge=0)):
    require(from_ is None or to is None or from_<=to,422,'Неверный диапазон дат')
    return invoke('payment','transactions',clean({'from':from_,'to':to,'status':status,'limit':limit,'offset':offset}),ctx)
@app.post('/v1/merchant/payouts',status_code=201,tags=['Merchant'])
def payout(p:Payout,ctx:Auth,idempotency_key:str=Header(alias='Idempotency-Key',min_length=1,max_length=200)):
    return idempotent('payment','payout',p.model_dump(mode='json'),ctx,201)
@app.get('/v1/merchant/transactions/export',tags=['Merchant'],response_class=Response,responses=EXPORT_RESPONSES)
def export(ctx:Auth,format:Literal['csv','xlsx']='csv',from_:datetime|None=Query(None,alias='from'),to:datetime|None=None,status:Literal['posted','pending','failed']|None=None):
    require(from_ is None or to is None or from_<=to,422,'Неверный диапазон дат')
    rows=[]
    offset=0
    while True:
        batch=clean(call('payment','transactions',clean({'from':from_,'to':to,'status':status,'offset':offset,'limit':1000}),ctx))['items']
        rows.extend(batch)
        if len(batch)<1000: break
        offset+=1000
    fields=['id','merchant_id','payment_id','order_item_id','type','amount','status','created_at']
    if format=='csv':
        out=io.StringIO()
        writer=csv.DictWriter(out,fields,extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)
        content=out.getvalue().encode('utf-8-sig'); mime='text/csv; charset=utf-8'
    else:
        book=Workbook();sheet=book.active;sheet.append(fields)
        for row in rows: sheet.append([row.get(k) for k in fields])
        out=io.BytesIO();book.save(out);content=out.getvalue();mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    return Response(content,media_type=mime,headers={'Content-Disposition':f'attachment; filename="transactions.{format}"'})
@app.post('/v1/merchant/documents',status_code=201,tags=['Merchant'])
def document(ctx:Auth,file:UploadFile=File(...),doc_type:str=Form(...,min_length=1,max_length=50)):
    ctx.identity('merchant')
    data=file.file.read(2*1024*1024+1)
    require(0<len(data)<=2*1024*1024,413,'Документ должен быть не больше 2 MiB')
    require(data.startswith(b'%PDF-') or data.startswith(b'\x89PNG\r\n\x1a\n'),422,'Допускаются PDF или PNG')
    id=uid();path=Path('/app/uploads')/id;path.parent.mkdir(exist_ok=True)
    path.write_bytes(data);path.chmod(0o600)
    try: return invoke('merchant','add_document',dict(id=id,doc_type=doc_type),ctx,201)
    except Exception:
        path.unlink(missing_ok=True)
        raise
@app.get('/v1/merchant/orders',tags=['Merchant'])
def merchant_orders(ctx:Auth,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return invoke('order','merchant_orders',dict(limit=limit,offset=offset),ctx)
@app.put('/v1/merchant/webhook',tags=['Merchant'])
def webhook(p:Webhook,ctx:Auth): return invoke('merchant','set_webhook',p.model_dump(),ctx)

@app.post('/v1/admin/merchants/{id}/approve',tags=['Admin'])
def approve(id:UUID,ctx:Auth): return invoke('admin_bff','approve',{'id':str(id)},ctx)
@app.patch('/v1/admin/products/{id}/block',tags=['Admin'])
def block_product(id:UUID,ctx:Auth): return invoke('admin_bff','block_product',{'id':str(id)},ctx)
@app.patch('/v1/admin/categories/{id}/commission',tags=['Admin'])
def commission(id:int,p:Commission,ctx:Auth): return invoke('admin_bff','commission',dict(p.model_dump(mode='json'),id=id),ctx)
@app.patch('/v1/admin/users/{id}/block',tags=['Admin'])
def block_user(id:UUID,p:Reason,ctx:Auth): return invoke('admin_bff','block_user',dict(p.model_dump(),id=str(id)),ctx)
@app.get('/v1/admin/fraud-alerts',tags=['Admin'])
def fraud_alerts(ctx:Auth,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return invoke('admin_bff','fraud_alerts',dict(limit=limit,offset=offset),ctx)
@app.patch('/v1/admin/fraud-alerts/{id}',tags=['Admin'])
def fraud_resolve(id:UUID,p:Fraud,ctx:Auth): return invoke('admin_bff','resolve_fraud',dict(p.model_dump(),id=str(id)),ctx)
@app.patch('/v1/admin/reviews/{id}/hide',tags=['Admin'])
def hide(id:UUID,ctx:Auth): return invoke('admin_bff','hide_review',{'id':str(id)},ctx)
@app.get('/v1/admin/merchants',tags=['Admin'])
def pending(ctx:Auth,status:Literal['pending','active','rejected']='pending',limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return invoke('admin_bff','pending',dict(status=status,limit=limit,offset=offset),ctx)

# Дополнения к исходным 35 операциям.
@app.get('/v1/categories',tags=['Catalog'])
def categories(ctx:Public): return invoke('catalog','categories',{},ctx)
@app.get('/v1/products/{id}/reviews',tags=['Catalog'])
def product_reviews(id:UUID,ctx:Public,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return invoke('catalog','reviews',dict(id=str(id),limit=limit,offset=offset),ctx)
@app.get('/v1/products/{id}/availability',tags=['Catalog'])
def availability(id:UUID,ctx:Public):
    call('catalog','get',{'id':str(id)},ctx)
    return invoke('inventory','availability',{'product_id':str(id)},ctx)
@app.get('/v1/merchants/{id}',tags=['Catalog'])
def public_store(id:UUID,ctx:Public): return invoke('merchant','public_store',{'id':str(id)},ctx)
@app.get('/v1/merchant/profile',tags=['Merchant'])
def merchant_profile(ctx:Auth): return invoke('merchant','profile',{},ctx)
@app.get('/v1/merchant/documents',tags=['Merchant'])
def merchant_documents(ctx:Auth): return invoke('merchant','documents',{},ctx)
@app.get('/v1/merchant/products',tags=['Merchant'])
def merchant_products(ctx:Auth,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return invoke('catalog','merchant_products',dict(limit=limit,offset=offset),ctx)
@app.get('/v1/merchant/inventory/{product_id}',tags=['Merchant'])
def inventory_get(product_id:UUID,ctx:Auth): return invoke('inventory','get',{'product_id':str(product_id)},ctx)
@app.get('/v1/admin/products',tags=['Admin'])
def admin_products(ctx:Auth,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return invoke('admin_bff','admin_products',dict(limit=limit,offset=offset),ctx)
@app.get('/v1/admin/reviews',tags=['Admin'])
def admin_reviews(ctx:Auth,limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    return invoke('admin_bff','admin_reviews',dict(limit=limit,offset=offset),ctx)
@app.post('/v1/mock-bank/challenges/{id}/confirm',tags=['Демо'])
def challenge(id:UUID,p:Challenge,ctx:Auth):
    call('payment','challenge',{'id':str(id)},ctx)
    try: r=httpx.post(f'http://mock-bank:8000/challenges/{id}/confirm',json=p.model_dump(),headers={'X-API-Key':os.environ['INTERNAL_API_KEY']},timeout=3)
    except httpx.HTTPError: raise Error(503,'Банк недоступен')
    require(r.status_code==200,r.status_code,'Ошибка mock challenge')
    return invoke('payment','webhook',r.json(),ctx)
@app.post('/v1/merchant/orders/{id}/dispatch',tags=['Merchant'])
def dispatch(id:UUID,ctx:Auth): return invoke('order','dispatch',{'id':str(id)},ctx)
@app.post('/v1/mock-logistics/{id}/deliver',tags=['Демо'])
def deliver(id:UUID,ctx:Auth):
    call('order','shipment_info',{'id':str(id)},ctx)
    try: r=httpx.post(f'http://mock-logistics:8000/deliver/{id}',headers={'X-API-Key':os.environ['INTERNAL_API_KEY']},timeout=3)
    except httpx.HTTPError: raise Error(503,'Логистика недоступна')
    require(r.status_code==200,r.status_code,'Ошибка mock logistics')
    return invoke('order','delivery_callback',r.json(),ctx)
@app.post('/v1/logistics/webhook',tags=['Merchant'],openapi_extra=callback_docs(LogisticsCallback))
async def delivery_webhook(request:Request,ctx:Public):
    raw=(await request.body()).decode()
    import anyio
    return await anyio.to_thread.run_sync(lambda:invoke('order','delivery_callback',dict(raw=raw,timestamp=request.headers.get('X-Timestamp',''),signature=request.headers.get('X-Signature','')),ctx))
@app.get('/v1/merchant/documents/{id}',tags=['Admin'],response_class=Response,responses={200:{'description':'Исходный PDF/PNG документа KYC','content':{'application/octet-stream':{'schema':{'type':'string','format':'binary'}}}}})
def download_document(id:UUID,ctx:Auth):
    call('merchant','document_info',{'id':str(id)},ctx)
    path=Path('/app/uploads')/str(id)
    require(path.is_file(),404,'Документ не найден')
    return Response(path.read_bytes(),media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename="{id}"'})

# Статика и SPA идут через тот же TLS Gateway. Служебные/API пути не
# маскируются SPA fallback; Swagger и исходные контракты сохраняются.
@app.get('/',include_in_schema=False)
@app.get('/{path:path}',include_in_schema=False)
async def frontend(request:Request,path:str=''):
    if path.split('/')[0] in ('v1','docs','redoc','openapi.json','health'):
        return JSONResponse({'detail':'Не найдено'},status_code=404)
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            result=await client.get('http://frontend:8080/'+path,params=request.query_params)
    except httpx.HTTPError:
        return JSONResponse({'detail':'Интерфейс запускается. Повторите запрос.'},status_code=503)
    headers={k:v for k,v in result.headers.items() if k in ('content-type','cache-control','etag')}
    headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin',
        'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"})
    return Response(result.content,status_code=result.status_code,headers=headers)

if __name__=='__main__':
    class TLS13(uvicorn.Config):
        def load(self):
            super().load()
            self.ssl.minimum_version=ssl.TLSVersion.TLSv1_3
            self.ssl.maximum_version=ssl.TLSVersion.TLSv1_3
    uvicorn.Server(TLS13(app,host='0.0.0.0',port=8443,ssl_keyfile='/app/certs/dev.key',ssl_certfile='/app/certs/dev.crt',proxy_headers=False,access_log=False)).run()
