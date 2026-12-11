from urllib.parse import urlparse
from shared.core import Error, decrypt, encrypt, event, require, uid
from shared.db import db, one

def profile(ctx, active=False):
    who=ctx.identity('merchant')
    with db() as c:
        row=one(c,'SELECT * FROM merchants WHERE user_id=%s',(who,))
    require(not active or row['status']=='active',403,'Требуется одобренная KYC')
    return row

def handle(op,p,ctx):
    if op=='public_store':
        with db() as c: return one(c,'SELECT id,store_name,status FROM merchants WHERE id=%s',(p['id'],))
    if op=='provision':
        ctx.internal('auth','seed')
        with db() as c:
            row=c.execute('INSERT INTO merchants(id,user_id,store_name,legal_name,bin_iin,status,created_at) VALUES(%s,%s,%s,%s,%s,\'pending\',now()) ON CONFLICT(user_id) DO UPDATE SET user_id=EXCLUDED.user_id RETURNING *',(uid(),p['user_id'],p['store_name'],p['legal_name'],p['bin_iin'])).fetchone()
            event(c,ctx,'merchant.provisioned',row['id'],{})
            return row
    if op=='seed_active':
        ctx.internal('seed')
        with db() as c:
            return one(c,"UPDATE merchants SET status='active',verified_at=now() WHERE user_id=%s RETURNING *",(p['user_id'],))
    if op=='webhook_for':
        ctx.internal('notification')
        with db() as c:
            rows=c.execute('SELECT * FROM merchant_webhooks WHERE merchant_id=%s AND is_active',(p['merchant_id'],)).fetchall()
            return [dict(id=r['id'],url=r['url'],secret=decrypt(r['secret_encrypted'])) for r in rows]
    if op in ('pending','approve','document_info'):
        ctx.identity('admin')
        with db() as c:
            if op=='pending':
                rows=c.execute('SELECT * FROM merchants WHERE status=%s ORDER BY created_at LIMIT %s OFFSET %s',(p.get('status','pending'),p.get('limit',50),p.get('offset',0))).fetchall()
                for r in rows: r['documents']=c.execute('SELECT * FROM merchant_documents WHERE merchant_id=%s',(r['id'],)).fetchall()
                return rows
            if op=='document_info': return one(c,'SELECT * FROM merchant_documents WHERE id=%s',(p['id'],))
            row=one(c,'SELECT * FROM merchants WHERE id=%s FOR UPDATE',(p['id'],))
            require(c.execute('SELECT 1 FROM merchant_documents WHERE merchant_id=%s',(row['id'],)).fetchone(),409,'Сначала загрузите KYC документ')
            c.execute("UPDATE merchant_documents SET status='approved',reviewed_by=%s WHERE merchant_id=%s",(ctx.identity(),row['id']))
            row=one(c,"UPDATE merchants SET status='active',verified_by=%s,verified_at=now() WHERE id=%s RETURNING *",(ctx.identity(),row['id']))
            event(c,ctx,'merchant.approved',row['id'],{})
            return row
    row=profile(ctx,active=op=='set_webhook')
    if op=='documents':
        with db() as c: return c.execute('SELECT * FROM merchant_documents WHERE merchant_id=%s ORDER BY created_at DESC',(row['id'],)).fetchall()
    if op=='profile': return row
    if op=='add_document':
        with db() as c:
            result=c.execute("INSERT INTO merchant_documents VALUES(%s,%s,%s,%s,'pending',NULL,now()) RETURNING *",(p['id'],row['id'],p['doc_type'],f'/v1/merchant/documents/{p["id"]}')).fetchone()
            event(c,ctx,'merchant.document_uploaded',row['id'],{'document_id':p['id']})
            return result
    if op=='set_webhook':
        u=urlparse(p['url'])
        require(u.scheme=='http' and u.hostname=='mock-merchant-crm' and u.port in (None,8000) and not u.username and not u.password and not u.fragment,422,'Локальный webhook допускает только http://mock-merchant-crm:8000')
        require(len(p['secret'])>=16,422,'Секрет минимум 16 символов')
        with db() as c:
            c.execute('UPDATE merchant_webhooks SET is_active=false WHERE merchant_id=%s',(row['id'],))
            wid=uid()
            c.execute('INSERT INTO merchant_webhooks VALUES(%s,%s,%s,%s,true,now())',(wid,row['id'],p['url'],encrypt(p['secret'])))
            event(c,ctx,'merchant.webhook_updated',row['id'],{})
            return dict(id=wid,url=p['url'],is_active=True)
    raise Error(404,'Неизвестная операция Merchant')
