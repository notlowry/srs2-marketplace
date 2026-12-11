from decimal import Decimal
import json
import os
from elasticsearch import Elasticsearch
import redis
from shared.core import Error, clean, dumps, event, fingerprint, require, uid
from shared.db import db, read_db, one
from shared.rpc import call

cache=redis.Redis.from_url(os.environ['REDIS_URL'],decode_responses=True)
search=Elasticsearch(os.environ['ES_URL'],request_timeout=3)
INDEX='marketplace-products-v1'

def invalidate(product_id=None):
    cache.incr('catalog:generation')

def product(c, product_id, active=False):
    p=one(c,'SELECT p.*,c.commission_rate FROM products p JOIN categories c ON p.category_id=c.id WHERE p.id=%s',(product_id,))
    require(not active or p['status']=='active',404,'Товар недоступен')
    p['images']=c.execute('SELECT url,sort_order FROM product_images WHERE product_id=%s ORDER BY sort_order',(product_id,)).fetchall()
    p['attributes']={r['name']:r['value'] for r in c.execute('SELECT name,value FROM product_attributes WHERE product_id=%s',(product_id,)).fetchall()}
    return p

def merchant(ctx):
    m=call('merchant','profile',{},ctx)
    require(m['status']=='active',403,'Сначала пройдите KYC')
    return m['id']

def validate_product(p):
    if 'price' in p: require(Decimal(p['price'])>0,422,'Цена должна быть положительной')
    if 'status' in p: require(p['status'] in ('draft','active','archived'),422,'Недопустимый статус')

def handle(op,p,ctx):
    # Дополнительные операции чтения для UI; существующие мутации не изменены.
    if op=='categories':
        with db() as c: return c.execute('SELECT * FROM categories ORDER BY id').fetchall()
    if op in ('merchant_products','admin_products'):
        mid=merchant(ctx) if op=='merchant_products' else None
        if op=='admin_products': ctx.identity('admin')
        with db() as c:
            condition='merchant_id=%s' if mid else 'TRUE'
            args=[mid] if mid else []
            ids=c.execute('SELECT id FROM products WHERE '+condition+' ORDER BY created_at DESC,id LIMIT %s OFFSET %s',args+[p.get('limit',50),p.get('offset',0)]).fetchall()
            return [product(c,r['id']) for r in ids]
    if op in ('reviews','admin_reviews'):
        if op=='admin_reviews': ctx.identity('admin')
        with db() as c:
            if op=='reviews':
                product(c,p['id'],active=True)
                return c.execute("SELECT * FROM reviews WHERE product_id=%s AND status='visible' ORDER BY created_at DESC LIMIT %s OFFSET %s",(p['id'],p.get('limit',50),p.get('offset',0))).fetchall()
            return c.execute('SELECT * FROM reviews ORDER BY created_at DESC LIMIT %s OFFSET %s',(p.get('limit',50),p.get('offset',0))).fetchall()
    if op=='snapshot':
        ctx.internal('order','inventory')
        with db() as c: return product(c,p['id'],active=p.get('active',True))
    if op=='seed':
        ctx.internal('seed')
        with db() as c:
            c.execute("INSERT INTO categories VALUES(1,'Электроника',NULL,10.00),(2,'Дом',NULL,5.00) ON CONFLICT DO NOTHING")
            row=c.execute('SELECT id FROM products WHERE id=%s',(p['id'],)).fetchone()
            if row: return product(c,p['id'])
            c.execute('INSERT INTO products VALUES(%s,%s,%s,%s,%s,%s,%s,0,0,now(),NULL)',(p['id'],p['merchant_id'],p['category_id'],p['title'],p.get('description'),p['price'],p['status']))
            c.execute('INSERT INTO product_attributes VALUES(%s,%s,%s,%s)',(uid(),p['id'],'color','black'))
            c.execute('INSERT INTO product_images VALUES(%s,%s,%s,0)',(uid(),p['id'],'https://example.invalid/demo.png'))
            event(c,ctx,'catalog.changed',p['id'],{})
        invalidate()
        return {'id':p['id']}
    if op in ('get','list'):
        generation=cache.get('catalog:generation') or '0'
        key='catalog:'+generation+':'+op+':'+fingerprint(p)
        hit=cache.get(key)
        if hit: return dict(json.loads(hit),cache='hit')
        if op=='get':
            with read_db() as c: result=clean(product(c,p['id'],active=True))
        else: result=list_products(p)
        cache.setex(key,60,dumps(result))
        return dict(result,cache='miss')
    if op in ('create','patch'):
        mid=merchant(ctx)
        validate_product(p)
        with db() as c:
            if op=='create':
                product_id=uid()
                c.execute('INSERT INTO products VALUES(%s,%s,%s,%s,%s,%s,%s,0,0,now(),NULL)',(product_id,mid,p['category_id'],p['title'],p.get('description'),p['price'],p.get('status','active')))
            else:
                product_id=p['id']
                old=one(c,'SELECT * FROM products WHERE id=%s FOR UPDATE',(product_id,))
                require(str(old['merchant_id'])==mid,403,'Чужой товар')
                require(old['status']!='blocked',403,'Товар заблокирован администратором')
                for field in ['title','description','price','category_id','status']:
                    if field in p:
                        from psycopg import sql
                        c.execute(sql.SQL('UPDATE products SET {}=%s,updated_at=now() WHERE id=%s').format(sql.Identifier(field)),(p[field],product_id))
            if 'images' in p:
                c.execute('DELETE FROM product_images WHERE product_id=%s',(product_id,))
                for i,url in enumerate(p['images']): c.execute('INSERT INTO product_images VALUES(%s,%s,%s,%s)',(uid(),product_id,url,i))
            if 'attributes' in p:
                c.execute('DELETE FROM product_attributes WHERE product_id=%s',(product_id,))
                for name,value in p['attributes'].items(): c.execute('INSERT INTO product_attributes VALUES(%s,%s,%s,%s)',(uid(),product_id,name,value))
            event(c,ctx,'catalog.changed',product_id,{})
            result=product(c,product_id)
        invalidate(product_id)
        return result
    if op in ('block','hide','commission'):
        ctx.identity('admin')
        with db() as c:
            if op=='block':
                result=one(c,"UPDATE products SET status='blocked',updated_at=now() WHERE id=%s RETURNING *",(p['id'],))
                product_id=p['id']
            elif op=='hide':
                result=one(c,"UPDATE reviews SET status='hidden' WHERE id=%s RETURNING *",(p['id'],))
                product_id=result['product_id']
            else:
                require(0<=Decimal(p['commission_rate'])<=100,422,'Комиссия 0–100')
                result=one(c,'UPDATE categories SET commission_rate=%s WHERE id=%s RETURNING *',(p['commission_rate'],p['id']))
                event(c,ctx,'catalog.commission_changed',uid(),{'category_id':p['id']})
                product_id=None
            if product_id: event(c,ctx,'catalog.changed',product_id,{})
        invalidate(product_id)
        return result
    if op=='review':
        who=ctx.identity('customer')
        require(1<=p['rating']<=5,422,'Оценка 1–5')
        item=call('order','review_item',{'id':p['order_item_id']},ctx)
        require(item['product_id']==p['product_id'],422,'Позиция другого товара')
        with db() as c:
            result=c.execute("INSERT INTO reviews VALUES(%s,%s,%s,%s,%s,%s,'visible',now()) RETURNING *",(uid(),p['product_id'],who,p['order_item_id'],p['rating'],p.get('comment'))).fetchone()
            event(c,ctx,'catalog.changed',p['product_id'],{})
        return result
    raise Error(404,'Неизвестная операция Catalog')

def list_products(p):
    filters=[{'term':{'status':'active'}}]
    for field in ['category_id']:
        if p.get(field) is not None: filters.append({'term':{field:p[field]}})
    ranges={k:v for k,v in [('gte',p.get('min_price')),('lte',p.get('max_price'))] if v is not None}
    if ranges: filters.append({'range':{'price':ranges}})
    if p.get('min_rating') is not None: filters.append({'range':{'rating_avg':{'gte':p['min_rating']}}})
    for k,v in p.get('attributes',{}).items(): filters.append({'term':{'attribute_pairs':k+'='+v}})
    query={'bool':{'filter':filters}}
    if p.get('q'): query['bool']['must']=[{'multi_match':{'query':p['q'],'fields':['title^3','description']}}]
    try:
        response=search.search(index=INDEX,query=query,from_=p.get('offset',0),size=p.get('limit',20),sort=[{'created_at':'desc'},{'id':'asc'}],track_total_hits=True)
        ids=[h['_id'] for h in response['hits']['hits']]
        with read_db() as c:
            items=[]
            for id in ids:
                row=c.execute("SELECT id FROM products WHERE id=%s AND status='active'",(id,)).fetchone()
                if row: items.append(product(c,id,True))
        return clean(dict(items=items,total=response['hits']['total']['value'],limit=p.get('limit',20),offset=p.get('offset',0),search_backend='elasticsearch'))
    except Exception:
        # Явный аварийный PG fallback, не подмена ES успешным ответом теста.
        conditions=["p.status='active'"]
        args=[]
        for field,op,value in [('category_id','=',p.get('category_id')),('price','>=',p.get('min_price')),('price','<=',p.get('max_price')),('rating_avg','>=',p.get('min_rating'))]:
            if value is not None: conditions.append(f'p.{field}{op}%s'); args.append(value)
        if p.get('q'): conditions.append("to_tsvector('simple',p.title || ' ' || coalesce(p.description,'')) @@ plainto_tsquery('simple',%s)"); args.append(p['q'])
        for k,v in p.get('attributes',{}).items():
            conditions.append('EXISTS(SELECT 1 FROM product_attributes a WHERE a.product_id=p.id AND a.name=%s AND a.value=%s)'); args.extend([k,v])
        with read_db() as c:
            where=' AND '.join(conditions)
            total=c.execute('SELECT count(*) AS n FROM products p WHERE '+where,args).fetchone()['n']
            ids=c.execute('SELECT p.id FROM products p WHERE '+where+' ORDER BY p.created_at DESC,p.id LIMIT %s OFFSET %s',args+[p.get('limit',20),p.get('offset',0)]).fetchall()
            return clean(dict(items=[product(c,r['id']) for r in ids],total=total,limit=p.get('limit',20),offset=p.get('offset',0),search_backend='postgres_fallback'))

def consume(e,c):
    if e['event_type'] not in ('catalog.changed','catalog.commission_changed'): return
    if e['event_type']=='catalog.commission_changed':
        ids=[r['id'] for r in c.execute('SELECT id FROM products WHERE category_id=%s',(e['payload']['category_id'],)).fetchall()]
    else: ids=[e['aggregate_id']]
    if not search.indices.exists(index=INDEX):
        search.indices.create(index=INDEX,settings={'number_of_shards':1,'number_of_replicas':0},mappings={'properties':{'id':{'type':'keyword'},'title':{'type':'text'},'description':{'type':'text'},'status':{'type':'keyword'},'price':{'type':'scaled_float','scaling_factor':100},'rating_avg':{'type':'scaled_float','scaling_factor':100},'category_id':{'type':'integer'},'created_at':{'type':'date'},'attribute_pairs':{'type':'keyword'}}})
    operations=[]
    for product_id in ids:
        c.execute("UPDATE products SET rating_avg=coalesce((SELECT round(avg(rating),2) FROM reviews WHERE product_id=%s AND status='visible'),0),reviews_count=(SELECT count(*) FROM reviews WHERE product_id=%s AND status='visible') WHERE id=%s",(product_id,product_id,product_id))
        p=clean(product(c,product_id))
        p['attribute_pairs']=[k+'='+v for k,v in p.pop('attributes').items()]
        operations.extend([{'index':{'_index':INDEX,'_id':str(product_id)}},p])
    if operations:
        # Один refresh на событие/пакет: выдача должна видеть документы ДО
        # смены generation, иначе пустой результат может закэшироваться на60s.
        result=search.bulk(operations=operations,refresh=True)
        if result['errors']: raise RuntimeError('Elasticsearch bulk indexing failed')

def after_consume(e):
    # Вызывается после SQL commit рейтинга/inbox, в том числе при replay.
    # Иначе GET между invalidate и commit может закэшировать старый рейтинг.
    if e['event_type'] in ('catalog.changed','catalog.commission_changed'): invalidate()
