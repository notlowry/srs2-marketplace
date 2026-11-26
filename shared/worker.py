"""Отдельный процесс outbox, consumer и recovery для одного домена."""
import importlib
import json
import os
from pathlib import Path
import threading
import time
from confluent_kafka import Producer, Consumer, KafkaException
from confluent_kafka.admin import AdminClient, NewTopic
from shared.core import Context, record, trace
from shared.db import db

TOPICS=['order.created','payment.succeeded','inventory.reserved','payment.failed','payment.refunded','inventory.released','inventory.confirmed','order.status_changed','catalog.changed','catalog.commission_changed','auth.registered','auth.login','auth.refresh','auth.blocked','auth.address_created','merchant.provisioned','merchant.approved','merchant.document_uploaded','merchant.webhook_updated','inventory.updated','order.cart_changed','payment.intent_created','payment.payout_requested','payment.payout_processed','payment.fraud_resolved']
SERVICE=os.environ.get('SERVICE')

def loop(fn,delay):
    while True:
        try: fn()
        except Exception as e:
            record('worker_retry',worker=fn.__name__,error_type=type(e).__name__,detail=str(e)[:180])
        time.sleep(delay)

def publish():
    producer=Producer({'bootstrap.servers':os.environ['KAFKA_BOOTSTRAP'],'enable.idempotence':True,'acks':'all','message.timeout.ms':5000})
    def batch():
        with db() as c:
            rows=c.execute('SELECT * FROM outbox_events WHERE NOT published ORDER BY created_at,id LIMIT 30 FOR UPDATE SKIP LOCKED').fetchall()
            for row in rows:
                result=[]
                producer.produce(row['event_type'],key=str(row['aggregate_id']),value=json.dumps(row['payload']),on_delivery=lambda err,msg:result.append(err))
                producer.flush(6)
                if not result or result[0]: raise RuntimeError('Kafka acknowledgement отсутствует')
                if os.environ.get('OUTBOX_CRASH_AFTER_ACK_ONCE')=='1' and row['event_type']==os.environ.get('OUTBOX_CRASH_EVENT_TYPE',row['event_type']) and not Path('/tmp/outbox-crashed').exists():
                    Path('/tmp/outbox-crashed').touch()
                    os._exit(73)
                c.execute('UPDATE outbox_events SET published=true WHERE id=%s',(row['id'],))
    loop(batch,.15)

def receive(module):
    consumer=Consumer({'bootstrap.servers':os.environ['KAFKA_BOOTSTRAP'],'group.id':'marketplace-'+SERVICE+'-v1','auto.offset.reset':'earliest','enable.auto.commit':False,'session.timeout.ms':10000,'max.poll.interval.ms':120000})
    consumer.subscribe(TOPICS)
    while True:
        message=consumer.poll(1)
        if message is None: continue
        if message.error():
            record('kafka_poll_error',error=str(message.error()))
            continue
        try:
            envelope=json.loads(message.value())
            trace.set(envelope['trace_id'])
            if SERVICE in ('notification','audit'):
                module.consume(envelope)
            else:
                with db() as c:
                    inserted=c.execute('INSERT INTO processed_events VALUES(%s,now()) ON CONFLICT DO NOTHING RETURNING event_id',(envelope['event_id'],)).fetchone()
                    if inserted: module.consume(envelope,c)
                if hasattr(module,'after_consume'): module.after_consume(envelope)
            consumer.commit(message=message,asynchronous=False)
        except Exception as e:
            record('consumer_retry',event_type=message.topic(),error_type=type(e).__name__,detail=str(e)[:160])
            # Текущий offset не пропускается даже если следующие сообщения доступны.
            consumer.seek(__import__('confluent_kafka').TopicPartition(message.topic(),message.partition(),message.offset()))
            time.sleep(1)

def main():
    admin=AdminClient({'bootstrap.servers':os.environ['KAFKA_BOOTSTRAP']})
    for _,future in admin.create_topics([NewTopic(t,num_partitions=3,replication_factor=1) for t in TOPICS]).items():
        try: future.result()
        except KafkaException as e:
            if e.args[0].code()!=__import__('confluent_kafka').KafkaError.TOPIC_ALREADY_EXISTS: raise
    module=importlib.import_module('services.'+SERVICE+'.domain')
    threads=[]
    if SERVICE not in ('notification','audit'):
        threads.append(threading.Thread(target=publish,daemon=True))
    if hasattr(module,'consume'):
        threads.append(threading.Thread(target=receive,args=(module,),daemon=True))
    if hasattr(module,'tick'):
        threads.append(threading.Thread(target=loop,args=(module.tick,.05 if SERVICE=='notification' else 2),daemon=True))
    for thread in threads: thread.start()
    while True:
        time.sleep(2)
        if any(not t.is_alive() for t in threads): raise RuntimeError('Worker thread exited')

if __name__=='__main__': main()
