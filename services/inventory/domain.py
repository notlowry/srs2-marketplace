from contextlib import contextmanager
from datetime import timedelta
import os
import threading
import redis
from shared.core import Context, Error, event, now, require, uid
from shared.db import db, one
from shared.rpc import call

cache=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True,socket_timeout=3)
RESERVE="""local stock=tonumber(redis.call('GET',KEYS[1])); if stock==nil or stock<tonumber(ARGV[1]) then return -1 end; return redis.call('DECRBY',KEYS[1],ARGV[1])"""
_sku_locks={}
_locks_guard=threading.Lock()

def stock_key(id): return f'product:{id}:stock'

@contextmanager
def product_lock(product_id):
    # Один contender на процесс вместо десятков polling loops по горячему Redis key.
    with _locks_guard:
        local=_sku_locks.setdefault(str(product_id),threading.RLock())
    require(local.acquire(timeout=7),503,'Inventory перегружен: SKU lock timeout')
    try:
        with cache.lock(f'inventory:lock:{product_id}',timeout=20,blocking_timeout=7,sleep=.02): yield
    except (redis.RedisError,redis.exceptions.LockError): raise Error(503,'Redis inventory временно недоступен')
    finally: local.release()

def reconcile(product_id):
    with db() as c:
        row=c.execute('SELECT stock_quantity-reserved_quantity AS available FROM inventory WHERE product_id=%s',(product_id,)).fetchone()
    if row: cache.set(stock_key(product_id),row['available'])

def handle(op,p,ctx):
    if op in ('availability','get'):
        if op=='availability':
            ctx.internal('gateway')
        else:
            mid=call('merchant','profile',{},ctx)['id']
            product=call('catalog','snapshot',{'id':p['product_id'],'active':False},ctx)
            require(product['merchant_id']==mid,403,'Чужой товар')
        with db() as c:
            row=c.execute('SELECT * FROM inventory WHERE product_id=%s',(p['product_id'],)).fetchone()
        if op=='availability': return {'available_quantity':row['stock_quantity']-row['reserved_quantity'] if row else 0}
        require(row,404,'Остаток ещё не задан')
        return row
    if op=='set':
        ctx.identity('merchant')
        m=call('merchant','profile',{},ctx)
        require(m['status']=='active',403,'Требуется KYC')
        product=call('catalog','snapshot',{'id':p['product_id'],'active':False},ctx)
        require(product['merchant_id']==m['id'],403,'Чужой товар')
        return set_stock(p,ctx)
    if op=='seed':
        ctx.internal('seed')
        with db() as c:
            exists=c.execute('SELECT * FROM inventory WHERE product_id=%s',(p['product_id'],)).fetchone()
        if exists: return exists
        return set_stock(p,ctx)
    ctx.internal('order','payment','inventory')
    if op=='reserve':
        quantity=p['quantity']
        require(type(quantity) is int and quantity>0,422,'Количество должно быть положительным целым')
        product_id=p['product_id']
        with product_lock(product_id):
            with db() as c:
                previous=c.execute('SELECT r.* FROM inventory_reservations r JOIN inventory i ON i.id=r.inventory_id WHERE i.product_id=%s AND r.order_id=%s',(product_id,p['order_id'])).fetchone()
            if previous:
                require(previous['quantity']==quantity and previous['status']=='reserved' and previous['expires_at']>now(),409,'Резерв уже завершён или отличается')
                return previous
            if cache.get(stock_key(product_id)) is None: reconcile(product_id)
            require(cache.eval(RESERVE,1,stock_key(product_id),quantity)!=-1,409,'Товар закончился')
            try:
                with db() as c:
                    row=c.execute('UPDATE inventory SET reserved_quantity=reserved_quantity+%s,updated_at=now() WHERE product_id=%s AND stock_quantity-reserved_quantity>=%s RETURNING *',(quantity,product_id,quantity)).fetchone()
                    require(row,409,'Товар закончился')
                    result=c.execute("INSERT INTO inventory_reservations VALUES(%s,%s,%s,%s,'reserved',%s,now()) RETURNING *",(uid(),row['id'],p['order_id'],quantity,now()+timedelta(seconds=int(os.environ.get('RESERVATION_TTL_SECONDS','900'))))).fetchone()
                    event(c,ctx,'inventory.reserved',p['order_id'],{'product_id':product_id,'quantity':quantity})
                return result
            except Exception:
                reconcile(product_id)
                raise
    if op in ('release','confirm','valid'):
        return transition(op,p['order_id'],ctx)
    raise Error(404,'Неизвестная операция Inventory')

def set_stock(p,ctx):
    quantity=p['stock_quantity']
    require(type(quantity) is int and quantity>=0,422,'Остаток должен быть неотрицательным целым')
    with product_lock(p['product_id']):
        with db() as c:
            result=c.execute('INSERT INTO inventory VALUES(%s,%s,%s,0,now()) ON CONFLICT(product_id) DO UPDATE SET stock_quantity=EXCLUDED.stock_quantity,updated_at=now() WHERE inventory.reserved_quantity<=EXCLUDED.stock_quantity RETURNING *',(uid(),p['product_id'],quantity)).fetchone()
            require(result,409,'Остаток меньше действующих резервов')
            event(c,ctx,'inventory.updated',p['product_id'],{'stock_quantity':quantity})
        reconcile(p['product_id'])
        return result

def transition(op,order_id,ctx):
    with db() as c:
        rows=c.execute('SELECT r.*,i.product_id FROM inventory_reservations r JOIN inventory i ON i.id=r.inventory_id WHERE r.order_id=%s ORDER BY i.product_id',(order_id,)).fetchall()
    require(rows,409,'Резервы отсутствуют')
    if op=='valid':
        return {'valid':all(r['status']=='reserved' and r['expires_at']>now() for r in rows)}
    # Все SKU блокируются в одном порядке. Confirm либо весь заказ, либо ни одной позиции.
    from contextlib import ExitStack
    with ExitStack() as stack:
        for product_id in sorted({str(r['product_id']) for r in rows}): stack.enter_context(product_lock(product_id))
        with db() as c:
            reserved=c.execute('SELECT * FROM inventory_reservations WHERE order_id=%s ORDER BY inventory_id FOR UPDATE',(order_id,)).fetchall()
            if op=='confirm':
                require(all(r['status']=='confirmed' or (r['status']=='reserved' and r['expires_at']>now()) for r in reserved),409,'Резерв истёк; требуется возврат')
            for r in reserved:
                if r['status']!='reserved': continue
                status='confirmed' if op=='confirm' else ('expired' if r['expires_at']<=now() else 'released')
                c.execute('UPDATE inventory_reservations SET status=%s WHERE id=%s',(status,r['id']))
                c.execute('UPDATE inventory SET reserved_quantity=reserved_quantity-%s,stock_quantity=stock_quantity-%s,updated_at=now() WHERE id=%s',(r['quantity'],r['quantity'] if op=='confirm' else 0,r['inventory_id']))
                event(c,ctx,'inventory.confirmed' if op=='confirm' else 'inventory.released',order_id,{'reservation_id':str(r['id']),'status':status})
        for row in rows: reconcile(row['product_id'])
    return {'status':'confirmed' if op=='confirm' else 'released'}

def tick():
    with db() as c:
        expired=c.execute("SELECT DISTINCT order_id FROM inventory_reservations WHERE status='reserved' AND expires_at<now() LIMIT 50").fetchall()
    for r in expired: transition('release',r['order_id'],Context(trace_id=uid(),caller='inventory'))
    with db() as c: products=c.execute('SELECT product_id FROM inventory').fetchall()
    for r in products:
        with product_lock(r['product_id']): reconcile(r['product_id'])

def consume(e,c):
    # Payment через Order orchestration подтверждает все резервы атомарно по заказу.
    if e['event_type']=='payment.failed':
        # Durable inbox и SQL side effects должны быть одной транзакцией; Order release идемпотентен.
        return
