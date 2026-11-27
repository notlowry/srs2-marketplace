from decimal import Decimal
import json
import os
import uuid
from psycopg.types.json import Jsonb
from shared.bank import bank
from shared.core import Context, Error, clean, decrypt, encrypt, event, fingerprint, money, require, uid, verify
from shared.db import db, lock, one
from shared.rpc import call
from shared.callbacks import BankCallback, parse_callback

def intent_view(payment):
    return dict(id=str(payment['id']),order_id=str(payment['order_id']),status=payment['status'],amount=money(payment['amount']),currency=payment['currency'],challenge_url=f'/v1/mock-bank/challenges/{payment["id"]}/confirm',challenge_id=str(payment['id']),methods=['mock_tok_success','mock_alt_success','mock_tok_fail','mock_tok_fraud'])

def create_intent(p,ctx):
    who=ctx.identity('customer')
    require(ctx.key,422,'Требуется Idempotency-Key')
    fp=fingerprint(p)
    # Только один внешний intent на заказ, независимо от клиентского ключа.
    with db() as c:
        lock(c,'payment-order:'+p['order_id'])
        previous=c.execute('SELECT * FROM payment_requests WHERE actor_id=%s AND request_key=%s',(who,ctx.key)).fetchone()
        if previous:
            require(previous['fingerprint']==fp,409,'Ключ использован с другим запросом')
            pay=one(c,'SELECT * FROM payments WHERE id=%s',(previous['payment_id'],))
        else:
            snapshot=call('order','payment_order',{'id':p['order_id']},ctx)
            pay=c.execute("SELECT * FROM payments WHERE order_id=%s AND status IN ('pending','requires_action','succeeded') ORDER BY created_at DESC LIMIT 1",(p['order_id'],)).fetchone()
            if pay:
                require(pay['status']!='succeeded',409,'Заказ уже оплачен')
            else:
                pay=c.execute("INSERT INTO payments(id,order_id,amount,currency,status,idempotency_key,created_at) VALUES(%s,%s,%s,%s,'pending',%s,now()) RETURNING *",(uid(),p['order_id'],snapshot['total_amount'],snapshot['currency'],fingerprint([who,ctx.key]))).fetchone()
                c.execute('INSERT INTO payment_snapshots VALUES(%s,%s,%s)',(pay['id'],who,Jsonb(snapshot['items'])))
                event(c,ctx,'payment.intent_created',pay['id'],{'order_id':p['order_id']})
            c.execute('INSERT INTO payment_requests VALUES(%s,%s,%s,%s)',(who,ctx.key,fp,pay['id']))
    if pay['status']=='pending':
        bank.post('/intents',dict(payment_id=str(pay['id']),order_id=str(pay['order_id']),amount=money(pay['amount']),currency=pay['currency']))
        with db() as c:
            pay=one(c,"UPDATE payments SET status='requires_action',updated_at=now() WHERE id=%s AND status IN ('pending','requires_action') RETURNING *",(pay['id'],))
    return intent_view(pay)

def callback(p,ctx):
    raw=p['raw'].encode()
    verify(os.environ['BANK_SECRET'],p['timestamp'],raw,p['signature'])
    body=parse_callback(BankCallback,raw)
    require(set(body)=={'event_id','payment_id','order_id','amount','currency','rrn','status','card_token','last4','failure_reason'},422,'Неверные поля callback')
    require(body['status'] in ('succeeded','failed'),422,'Неверный статус callback')
    require(body['card_token'] in ('mock_tok_success','mock_alt_success','mock_tok_fail','mock_tok_fraud'),422,'Допускаются только синтетические токены')
    with db() as c:
        pay=one(c,'SELECT * FROM payments WHERE id=%s FOR UPDATE',(body['payment_id'],))
        require(str(pay['order_id'])==body['order_id'] and pay['amount']==Decimal(body['amount']) and pay['currency']==body['currency'] and body['rrn']==('MOCK-'+str(pay['id'])),409,'Callback не совпадает с платежом')
        safe=dict(body,card_token='redacted:'+fingerprint(body['card_token']))
        previous=c.execute('SELECT payload FROM payment_callbacks WHERE id=%s',(body['event_id'],)).fetchone()
        if previous:
            require(previous['payload']==safe,409,'Event ID использован с другим payload')
            return {'id':str(pay['id']),'status':pay['status'],'duplicate':True}
        if pay['status']=='blocked' and pay['failure_reason']=='admin_block':
            # Банк мог завершить уже начатый challenge одновременно с блокировкой.
            # Устойчивый refund по payment_id безопасен при повторе callback/crash.
            if body['status']=='succeeded':
                bank.post('/refunds',dict(payment_id=str(pay['id']),order_id=str(pay['order_id'])))
            c.execute('INSERT INTO payment_callbacks(id,payload) VALUES(%s,%s)',(body['event_id'],Jsonb(safe)))
            c.execute('UPDATE payments SET acquirer_rrn=%s,card_token=%s,card_last4=%s,updated_at=now() WHERE id=%s',
                      (body['rrn'],encrypt(body['card_token']),body['last4'],pay['id']))
            event(c,ctx,'payment.failed',pay['id'],dict(order_id=str(pay['order_id']),
                  reason='admin_block',bank_refunded=body['status']=='succeeded'))
            return {'id':str(pay['id']),'status':'blocked'}
        if pay['status'] in ('succeeded','refunded','failed','blocked'):
            require(pay['status']==body['status'] or pay['status']=='refunded' and body['status']=='succeeded' or pay['status']=='blocked' and body['status']=='failed',409,'Платёж уже завершён')
            return {'id':str(pay['id']),'status':pay['status'],'duplicate':True}
        require(pay['status'] in ('pending','requires_action'),409,'Платёж недоступен')
        snapshot=one(c,'SELECT * FROM payment_snapshots WHERE payment_id=%s',(pay['id'],))
        merchants=sorted({i['merchant_id'] for i in snapshot['items']})
        for mid in merchants: lock(c,'balance:'+mid)
        status=body['status']
        fraud=body['failure_reason']=='fraud_rule'
        if fraud:
            status='blocked'
            c.execute("INSERT INTO fraud_alerts VALUES(%s,%s,%s,'synthetic_fraud_token',100,'open',NULL,now())",(uid(),pay['id'],snapshot['customer_id']))
        c.execute('UPDATE payments SET status=%s,card_token=%s,card_last4=%s,acquirer_rrn=%s,failure_reason=%s,updated_at=now() WHERE id=%s',(status,encrypt(body['card_token']),body['last4'],body['rrn'],body['failure_reason'],pay['id']))
        # Raw card token не сохраняется в callback/inbox: только hash сопоставления.
        c.execute('INSERT INTO payment_callbacks(id,payload) VALUES(%s,%s)',(body['event_id'],Jsonb(safe)))
        ctx.actor={'sub':str(snapshot['customer_id']),'role':'customer'}
        if status=='succeeded':
            for item in snapshot['items']:
                gross=Decimal(item['price_at_purchase'])*item['quantity']
                commission=Decimal(money(gross*Decimal(item['commission_rate'])/100))
                for kind,amount in [('gross',gross),('commission',-commission)]:
                    c.execute("INSERT INTO merchant_transactions VALUES(%s,%s,%s,%s,%s,%s,'pending',now()) ON CONFLICT DO NOTHING",(uid(),item['merchant_id'],pay['id'],item['id'],kind,amount))
        event(c,ctx,'payment.succeeded' if status=='succeeded' else 'payment.failed',pay['id'],dict(order_id=body['order_id'],merchant_ids=merchants,items=snapshot['items']))
        return {'id':str(pay['id']),'status':status}

def ledger(p,ctx):
    mid=call('merchant','profile',{},ctx)['id']
    conditions=['merchant_id=%s']
    args=[mid]
    for field,op,key in [('created_at','>=','from'),('created_at','<=','to'),('status','=','status')]:
        if p.get(key): conditions.append(field+op+'%s'); args.append(p[key])
    with db() as c:
        rows=c.execute('SELECT * FROM merchant_transactions WHERE '+' AND '.join(conditions)+' ORDER BY created_at,id LIMIT %s OFFSET %s',args+[p.get('limit',1000),p.get('offset',0)]).fetchall()
        balance=c.execute("SELECT coalesce(sum(amount),0) AS balance FROM merchant_transactions WHERE merchant_id=%s AND status='posted'",(mid,)).fetchone()['balance']
    return dict(items=rows,balance=balance,currency='KZT')

def payout(p,ctx):
    mid=call('merchant','profile',{},ctx)['id']
    require(ctx.key,422,'Для вывода нужен Idempotency-Key')
    amount=Decimal(p['amount'])
    require(amount>0 and p['iban'].startswith('DEMO-KZ-') and len(p['iban'])<=40,422,'Используйте синтетический счёт DEMO-KZ-...')
    fp=fingerprint(p)
    with db() as c:
        lock(c,'balance:'+mid)
        existing=c.execute('SELECT p.*,r.fingerprint FROM payouts p JOIN payout_requests r ON r.payout_id=p.id WHERE r.merchant_id=%s AND r.request_key=%s',(mid,ctx.key)).fetchone()
        if existing:
            require(existing.pop('fingerprint')==fp,409,'Ключ использован с другим запросом')
            return existing
        balance=c.execute("SELECT coalesce(sum(amount),0) AS balance FROM merchant_transactions WHERE merchant_id=%s AND status='posted'",(mid,)).fetchone()['balance']
        require(balance>=amount,409,'Недостаточно доступных средств')
        payout_id=uid()
        result=c.execute("INSERT INTO payouts VALUES(%s,%s,%s,%s,'pending',now(),NULL) RETURNING *",(payout_id,mid,amount,'DEMO-****'+p['iban'][-4:])).fetchone()
        c.execute('INSERT INTO payout_requests VALUES(%s,%s,%s,%s,%s)',(payout_id,mid,ctx.key,fp,encrypt(p['iban'])))
        c.execute("INSERT INTO merchant_transactions VALUES(%s,%s,NULL,NULL,'payout',%s,'posted',now())",(payout_id,mid,-amount))
        event(c,ctx,'payment.payout_requested',payout_id,{'merchant_id':mid,'amount':money(amount)})
        return result

def refund(payment_id,ctx):
    ctx.internal('order')
    with db() as c:
        pay=one(c,'SELECT * FROM payments WHERE id=%s FOR UPDATE',(payment_id,))
        if pay['status']=='refunded': return {'status':'refunded'}
        require(pay['status']=='succeeded',409,'Возврат только успешной оплаты')
        snap=one(c,'SELECT * FROM payment_snapshots WHERE payment_id=%s',(payment_id,))
        for mid in sorted({i['merchant_id'] for i in snap['items']}): lock(c,'balance:'+mid)
        bank.post('/refunds',dict(payment_id=payment_id,order_id=str(pay['order_id'])))
        for item in snap['items']:
            row=c.execute('SELECT sum(amount) AS amount,min(status::text) AS status FROM merchant_transactions WHERE payment_id=%s AND order_item_id=%s',(payment_id,item['id'])).fetchone()
            c.execute('INSERT INTO merchant_transactions VALUES(%s,%s,%s,%s,\'refund\',%s,%s,now()) ON CONFLICT DO NOTHING',(uid(),item['merchant_id'],payment_id,item['id'],-row['amount'],row['status']))
        c.execute("UPDATE payments SET status='refunded',updated_at=now() WHERE id=%s",(payment_id,))
        event(c,ctx,'payment.refunded',payment_id,{'order_id':str(pay['order_id'])})
        return {'status':'refunded'}

def handle(op,p,ctx):
    if op=='intent': return create_intent(p,ctx)
    if op=='webhook': return callback(p,ctx)
    if op=='refund': return refund(p['id'],ctx)
    if op=='challenge':
        who=ctx.identity('customer')
        with db() as c:
            row=one(c,'SELECT p.*,s.customer_id FROM payments p JOIN payment_snapshots s ON s.payment_id=p.id WHERE p.id=%s',(p['id'],))
            require(str(row['customer_id'])==who,403,'Чужой платёж')
            require(row['status']!='blocked',409,'Платёж заблокирован')
            return intent_view(row)
    if op=='transactions': return ledger(p,ctx)
    if op=='payout': return payout(p,ctx)
    if op in ('fraud_alerts','resolve_fraud'):
        ctx.identity('admin')
        with db() as c:
            if op=='fraud_alerts': return c.execute('SELECT * FROM fraud_alerts ORDER BY created_at DESC LIMIT %s OFFSET %s',(p.get('limit',50),p.get('offset',0))).fetchall()
            require(p['status'] in ('resolved','blocked'),422,'Неверный статус')
            row=one(c,'UPDATE fraud_alerts SET status=%s,resolved_by=%s WHERE id=%s RETURNING *',(p['status'],ctx.identity(),p['id']))
            if p['status']=='blocked' and row['payment_id']:
                pay=one(c,'SELECT * FROM payments WHERE id=%s FOR UPDATE',(row['payment_id'],))
                require(pay['status'] not in ('succeeded','refunded'),409,'Завершённое списание нельзя блокировать')
                if pay['status']!='blocked':
                    c.execute("UPDATE payments SET status='blocked',failure_reason='admin_block',updated_at=now() WHERE id=%s",(pay['id'],))
                    event(c,ctx,'payment.failed',pay['id'],dict(order_id=str(pay['order_id']),reason='admin_block'))
            event(c,ctx,'payment.fraud_resolved',row['id'],{'status':p['status']})
            return row
    raise Error(404,'Неизвестная операция Payment')

def consume(e,c):
    if e['event_type']=='order.status_changed' and e['payload']['status']=='paid':
        # merchant locks согласованы с payout/refund, чтобы баланс не менялся незаметно.
        rows=c.execute('SELECT DISTINCT merchant_id FROM merchant_transactions t JOIN payments p ON p.id=t.payment_id WHERE p.order_id=%s ORDER BY merchant_id',(e['aggregate_id'],)).fetchall()
        for row in rows: lock(c,'balance:'+str(row['merchant_id']))
        c.execute("UPDATE merchant_transactions SET status='posted' WHERE payment_id IN(SELECT id FROM payments WHERE order_id=%s AND status='succeeded') AND status='pending'",(e['aggregate_id'],))

def tick():
    with db() as c:
        pending=c.execute("SELECT p.*,r.iban_encrypted FROM payouts p JOIN payout_requests r ON r.payout_id=p.id WHERE p.status IN ('pending','processing') LIMIT 20").fetchall()
    for payout in pending:
        with db() as c:
            lock(c,'balance:'+str(payout['merchant_id']))
            current=one(c,'SELECT * FROM payouts WHERE id=%s FOR UPDATE',(payout['id'],))
            if current['status'] not in ('pending','processing'): continue
            reply=bank.post('/payouts',dict(id=str(payout['id']),amount=money(payout['amount']),iban=decrypt(payout['iban_encrypted'])))
            status=reply['status']
            c.execute('UPDATE payouts SET status=%s,processed_at=now() WHERE id=%s',(status,payout['id']))
            if status=='failed':
                reversal=str(uuid.uuid5(payout['id'],'reversal'))
                c.execute("INSERT INTO merchant_transactions VALUES(%s,%s,NULL,NULL,'payout_reversal',%s,'posted',now()) ON CONFLICT DO NOTHING",(reversal,payout['merchant_id'],payout['amount']))
            event(c,Context(trace_id=uid()),'payment.payout_processed',payout['id'],{'status':status})
