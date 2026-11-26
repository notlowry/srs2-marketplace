"""Реальное доменное событие во время остановки собственного Kafka broker."""
import argparse
import json
from pathlib import Path
from tests.integration.conftest import Api,database,eventually

def main():
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['write','verify']);args=parser.parse_args()
    path=Path('/app/artifacts/broker-probe.json')
    if args.phase=='write':
        api=Api();seller=api.login('merchant@demo.local','Demo-Password-2026!')['access_token']
        product=api.product(seller,stock=2);customer=api.customer();order=api.checkout(customer,product).json()
        with database('order') as c:
            e=c.execute("SELECT id,published FROM outbox_events WHERE aggregate_id=%s AND event_type='order.created'",(order['id'],)).fetchone()
            assert e and not e['published']
        path.write_text(json.dumps(dict(order_id=order['id'],event_id=str(e['id']))))
        print('PASS: Gateway создал реальный заказ при недоступном брокере; событие сохранено unpublished в том же SQL commit.')
    else:
        probe=json.loads(path.read_text())
        def delivered():
            with database('order') as c:
                published=c.execute('SELECT published FROM outbox_events WHERE id=%s',(probe['event_id'],)).fetchone()['published']
            with database('audit') as c:
                count=c.execute('SELECT count(*) n FROM audit_logs WHERE id=%s',(probe['event_id'],)).fetchone()['n']
            return published and count==1
        eventually(delivered,60)
        print('PASS: после восстановления Kafka outbox опубликован, Audit получил событие ровно один раз.')

if __name__=='__main__':main()
