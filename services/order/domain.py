from decimal import Decimal
import json
from shared.callbacks import LogisticsCallback, parse_callback
import os
import httpx
from psycopg.types.json import Jsonb
from shared.core import Context, Error, clean, decrypt, dumps, encrypt, event, fingerprint, money, now, require, sign, uid, verify
from shared.db import db, lock, one
from shared.rpc import call

def history(c,ctx,order_id,status):
    c.execute('INSERT INTO order_status_history VALUES(%s,%s,%s,%s,NULL,now())',(uid(),order_id,status,ctx.actor.get('sub') if ctx.actor else None))

def detail(c,order_id,who=None):
    order=one(c,'SELECT * FROM orders WHERE id=%s',(order_id,))
    require(who is None or str(order['customer_id'])==who,403,'Чужой заказ')
    order['shipping_address']=json.loads(decrypt(order['shipping_address']['encrypted']))
    order['items']=c.execute('SELECT * FROM order_items WHERE order_id=%s ORDER BY id',(order_id,)).fetchall()
    order['history']=c.execute('SELECT * FROM order_status_history WHERE order_id=%s ORDER BY changed_at,id',(order_id,)).fetchall()
    return clean(order)

def cart(c,who):
    result=c.execute('INSERT INTO carts VALUES(%s,%s,now()) ON CONFLICT(user_id) DO UPDATE SET user_id=EXCLUDED.user_id RETURNING *',(uid(),who)).fetchone()
    result['items']=c.execute('SELECT * FROM cart_items WHERE cart_id=%s ORDER BY id',(result['id'],)).fetchall()
    return result

def checkout(p,ctx):
    who=ctx.identity('customer')
    require(ctx.key,422,'Требуется Idempotency-Key')
    fp=fingerprint(p)
    with db() as c:
        lock(c,who)
        saga=c.execute('SELECT * FROM checkout_sagas WHERE customer_id=%s AND idempotency_key=%s',(who,ctx.key)).fetchone()
        if saga:
            require(saga['fingerprint']==fp,409,'Ключ использован с другим запросом')
            if saga['state']=='done': return json.loads(decrypt(saga['response']['encrypted']))
            if saga['state']=='failed': raise Error(saga['response']['status'],saga['response']['detail'])
            raise Error(409,'Checkout уже обрабатывается; повторите запрос')
        require(not c.execute("SELECT 1 FROM checkout_sagas WHERE customer_id=%s AND state='running'",(who,)).fetchone(),409,'Другой checkout уже обрабатывается')
        current=cart(c,who)
        require(current['items'],409,'Корзина пуста')
        address=call('auth','address',{'id':p['address_id']},ctx)
        items=[]
        for item in current['items']:
            product=call('catalog','snapshot',{'id':str(item['product_id'])},ctx)
            items.append(dict(id=uid(),product_id=product['id'],merchant_id=product['merchant_id'],product_title=product['title'],quantity=item['quantity'],price_at_purchase=product['price'],commission_rate=product['commission_rate']))
        plan=dict(order_id=uid(),customer_id=who,cart_id=str(current['id']),items=items,shipping_address={'encrypted':encrypt(dumps(address))},delivery_method=p['delivery_method'],total_amount=money(sum(Decimal(i['price_at_purchase'])*i['quantity'] for i in items)),trace_id=ctx.trace_id,idempotency_key=ctx.key)
        c.execute("INSERT INTO checkout_sagas(id,customer_id,idempotency_key,fingerprint,state,payload) VALUES(%s,%s,%s,%s,'running',%s)",(plan['order_id'],who,ctx.key,fp,Jsonb(plan)))
    return run_saga(plan,ctx)

def run_saga(plan,ctx):
    order_id=plan['order_id']
    # Session advisory lock защищает восстановление и первичный запрос в разных процессах.
    with db() as guard:
        lock(guard,'saga:'+order_id)
        state=one(guard,'SELECT * FROM checkout_sagas WHERE id=%s',(order_id,))
        if state['state']=='done': return json.loads(decrypt(state['response']['encrypted']))
        if state['state']=='failed': raise Error(state['response']['status'],state['response']['detail'])
        try:
            for item in plan['items']:
                call('inventory','reserve',dict(order_id=order_id,product_id=item['product_id'],quantity=item['quantity']),ctx)
            if os.environ.get('CHECKOUT_CRASH_AFTER_RESERVE_ONCE')=='1':
                from pathlib import Path
                marker=Path('/tmp/saga-crashed')
                if not marker.exists():
                    marker.touch()
                    os._exit(74)
            with guard.transaction():
                c=guard
                lock(c,plan['customer_id'])
                # Повтор после crash использует тот же order UUID / reservation IDs.
                c.execute("INSERT INTO orders VALUES(%s,%s,%s,'KZT','pending',%s,%s,%s,now(),NULL)",(order_id,plan['customer_id'],plan['total_amount'],plan['delivery_method'],Jsonb(plan['shipping_address']),plan['idempotency_key']))
                for i in plan['items']:
                    c.execute("INSERT INTO order_items VALUES(%s,%s,%s,%s,%s,%s,%s,%s,'pending')",(i['id'],order_id,i['product_id'],i['merchant_id'],i['product_title'],i['quantity'],i['price_at_purchase'],i['commission_rate']))
                history(c,ctx,order_id,'pending')
                c.execute('DELETE FROM cart_items WHERE cart_id=%s',(plan['cart_id'],))
                c.execute('UPDATE carts SET updated_at=now() WHERE id=%s',(plan['cart_id'],))
                event(c,ctx,'order.created',order_id,{'customer_id':plan['customer_id']})
                response=detail(c,order_id)
                c.execute("UPDATE checkout_sagas SET state='done',response=%s,updated_at=now() WHERE id=%s",(Jsonb({'encrypted':encrypt(dumps(response))}),order_id))
            return response
        except Error as e:
            # При transient сохраняем running, чтобы воркер завершил/компенсировал.
            if e.status>=500: raise
            try: call('inventory','release',{'order_id':order_id},ctx)
            except Error as release_error:
                if release_error.status>=500: raise
            guard.execute("UPDATE checkout_sagas SET state='failed',response=%s,updated_at=now() WHERE id=%s",(Jsonb({'status':e.status,'detail':e.message}),order_id))
            # Возврат ошибки после выхода нужен, иначе transaction rollback отменит state.
            failed=e
    if 'failed' in locals(): raise failed

def handle(op,p,ctx):
    if op=='checkout': return checkout(p,ctx)
    if op=='shipment_info':
        mid=call('merchant','profile',{},ctx)['id']
        with db() as c: return one(c,'SELECT * FROM shipments WHERE id=%s AND merchant_id=%s',(p['id'],mid))
    if op=='payment_order':
        ctx.internal('payment')
        who=ctx.identity('customer')
        with db() as c: result=detail(c,p['id'],who)
        require(result['status']=='pending',409,'Заказ уже оплачен или завершён')
        require(call('inventory','valid',{'order_id':p['id']},ctx)['valid'],409,'Резерв истёк')
        result.pop('shipping_address',None)
        return result
    if op=='review_item':
        who=ctx.identity('customer')
        with db() as c:
            item=one(c,'SELECT i.*,o.customer_id FROM order_items i JOIN orders o ON o.id=i.order_id WHERE i.id=%s',(p['id'],))
            require(str(item['customer_id'])==who,403,'Чужая покупка')
            require(item['item_status']=='delivered',409,'Отзыв доступен после доставки')
            return item
    if op=='delivery_callback':
        ctx.internal('gateway')
        raw=p['raw'].encode()
        verify(os.environ['LOGISTICS_SECRET'],p['timestamp'],raw,p['signature'])
        body=parse_callback(LogisticsCallback,raw)
        with db() as c:
            lock(c,body['order_id'])
            previous=c.execute('SELECT 1 FROM delivery_callbacks WHERE id=%s',(body['event_id'],)).fetchone()
            if previous: return {'status':'delivered','duplicate':True}
            shipment=one(c,'SELECT * FROM shipments WHERE id=%s AND order_id=%s AND merchant_id=%s FOR UPDATE',(body['shipment_id'],body['order_id'],body['merchant_id']))
            require(shipment['status'] in ('shipped','delivered'),409,'Отгрузка не завершена')
            c.execute("UPDATE shipments SET status='delivered' WHERE id=%s",(shipment['id'],))
            c.execute("UPDATE order_items SET item_status='delivered' WHERE order_id=%s AND merchant_id=%s",(body['order_id'],body['merchant_id']))
            c.execute('INSERT INTO delivery_callbacks(id) VALUES(%s)',(body['event_id'],))
            aggregate(c,ctx,body['order_id'])
            return {'status':'delivered'}
    if op in ('merchant_orders','confirm','dispatch'):
        mid=call('merchant','profile',{},ctx)['id']
        with db() as c:
            if op=='merchant_orders':
                rows=c.execute("SELECT i.* FROM order_items i WHERE merchant_id=%s AND item_status IN ('paid','assembling','shipped') ORDER BY order_id,id LIMIT %s OFFSET %s",(mid,p.get('limit',50),p.get('offset',0))).fetchall()
                return clean({'items':rows})
            lock(c,p['id'])
            items=c.execute('SELECT * FROM order_items WHERE order_id=%s AND merchant_id=%s FOR UPDATE',(p['id'],mid)).fetchall()
            require(items,404,'Позиции продавца не найдены')
            target='assembling' if op=='confirm' else 'shipped'
            allowed=('paid','assembling') if op=='confirm' else ('assembling','shipped')
            require(all(i['item_status'] in allowed for i in items),409,'Неверный переход статуса')
            shipment=None
            if op=='dispatch':
                shipment=c.execute("INSERT INTO shipments(id,order_id,merchant_id,status) VALUES(%s,%s,%s,'pending') ON CONFLICT(order_id,merchant_id) DO UPDATE SET order_id=EXCLUDED.order_id RETURNING *",(uid(),p['id'],mid)).fetchone()
                try:
                    r=httpx.post('http://mock-logistics:8000/shipments',json=clean(dict(id=shipment['id'],order_id=p['id'],merchant_id=mid)),headers={'X-API-Key':os.environ['INTERNAL_API_KEY']},timeout=3)
                    require(r.status_code==200,503,'Логистика недоступна')
                except httpx.HTTPError: raise Error(503,'Логистика недоступна')
                c.execute("UPDATE shipments SET status='shipped' WHERE id=%s",(shipment['id'],))
            c.execute('UPDATE order_items SET item_status=%s WHERE order_id=%s AND merchant_id=%s',(target,p['id'],mid))
            aggregate(c,ctx,p['id'])
            return dict(order_id=p['id'],item_status=target,shipment_id=str(shipment['id']) if shipment else None)
    who=ctx.identity('customer')
    with db() as c:
        if op=='orders':
            ids=c.execute('SELECT id FROM orders WHERE customer_id=%s ORDER BY created_at DESC LIMIT %s OFFSET %s',(who,p.get('limit',20),p.get('offset',0))).fetchall()
            return [detail(c,r['id'],who) for r in ids]
        if op=='get': return detail(c,p['id'],who)
        if op=='cart': return cart(c,who)
        if op in ('add_item','patch_item','delete_item'):
            lock(c,who)
            require(not c.execute("SELECT 1 FROM checkout_sagas WHERE customer_id=%s AND state='running'",(who,)).fetchone(),409,'Checkout обрабатывается')
            current=cart(c,who)
            if op=='add_item':
                call('catalog','snapshot',{'id':p['product_id']},ctx)
                result=c.execute('INSERT INTO cart_items VALUES(%s,%s,%s,%s) ON CONFLICT(cart_id,product_id) DO UPDATE SET quantity=cart_items.quantity+EXCLUDED.quantity RETURNING *',(uid(),current['id'],p['product_id'],p['quantity'])).fetchone()
            elif op=='patch_item': result=one(c,'UPDATE cart_items SET quantity=%s WHERE id=%s AND cart_id=%s RETURNING *',(p['quantity'],p['id'],current['id']))
            else: result=one(c,'DELETE FROM cart_items WHERE id=%s AND cart_id=%s RETURNING *',(p['id'],current['id']))
            c.execute('UPDATE carts SET updated_at=now() WHERE id=%s',(current['id'],))
            event(c,ctx,'order.cart_changed',current['id'],{})
            return result
    raise Error(404,'Неизвестная операция Order')

def aggregate(c,ctx,order_id):
    order=one(c,'SELECT * FROM orders WHERE id=%s FOR UPDATE',(order_id,))
    states=[r['item_status'] for r in c.execute('SELECT item_status FROM order_items WHERE order_id=%s',(order_id,)).fetchall()]
    rank=['pending','paid','assembling','shipped','delivered']
    status=min(states,key=rank.index)
    if status!=order['status']:
        c.execute('UPDATE orders SET status=%s,updated_at=now() WHERE id=%s',(status,order_id))
        history(c,ctx,order_id,status)
        event(c,ctx,'order.status_changed',order_id,{'status':status})

def consume(e,c):
    kind=e['event_type']
    if kind not in ('payment.succeeded','payment.failed','payment.refunded','inventory.released'): return
    ctx=Context(trace_id=e['trace_id'],caller='order',actor={'sub':e['actor_id']} if e.get('actor_id') else None)
    order_id=e['aggregate_id'] if kind=='inventory.released' else e['payload']['order_id']
    lock(c,order_id)
    order=c.execute('SELECT * FROM orders WHERE id=%s FOR UPDATE',(order_id,)).fetchone()
    if not order: return  # Компенсированный checkout мог не создать заказ.
    if kind=='inventory.released':
        if e['payload'].get('status')!='expired' or order['status']!='pending': return
        status='cancelled'
    elif kind=='payment.succeeded':
        if order['status'] in ('paid','assembling','shipped','delivered','refunded'): return
        if order['status'] in ('cancelled','failed'):
            call('payment','refund',{'id':e['aggregate_id']},ctx)
            status='refunded'
        else:
            try: call('inventory','confirm',{'order_id':order_id},ctx)
            except Error as err:
                if err.status>=500: raise
                call('payment','refund',{'id':e['aggregate_id']},ctx)
                status='refunded'
            else: status='paid'
    elif kind=='payment.refunded': status='refunded'
    else:
        if order['status']!='pending': return
        call('inventory','release',{'order_id':order_id},ctx)
        status='failed'
    if order['status']==status: return
    c.execute('UPDATE orders SET status=%s,updated_at=now() WHERE id=%s',(status,order_id))
    item_status=status if status in ('paid','refunded') else 'cancelled'
    c.execute('UPDATE order_items SET item_status=%s WHERE order_id=%s',(item_status,order_id))
    history(c,ctx,order_id,status)
    event(c,ctx,'order.status_changed',order_id,{'status':status})

def tick():
    with db() as c:
        rows=c.execute("SELECT * FROM checkout_sagas WHERE state='running' AND updated_at<now()-interval '20 seconds' ORDER BY updated_at LIMIT 10").fetchall()
    for row in rows:
        plan=row['payload']
        try: run_saga(plan,Context(trace_id=plan['trace_id'],caller='order',actor={'sub':plan['customer_id'],'role':'customer'}))
        except Error: pass
