"""Умеренная нагрузка на настоящий HTTPS каталог или checkout.
Не утверждает достижения NFR1. Выводит observed RPS, ошибки, p95/p99 и окружение.
"""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import argparse
import json
import os
import platform
import math
from pathlib import Path
import time
import uuid
import httpx

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--seconds',type=int,default=10)
    parser.add_argument('--users',type=int,default=4)
    parser.add_argument('--interval',type=float,default=.1)
    parser.add_argument('--scenario',choices=['catalog','checkout','replay'],default='catalog')
    parser.add_argument('--output',help='Путь JSON результата, например /app/artifacts/load-catalog.json')
    args=parser.parse_args()
    if args.seconds<=0 or args.users<=0 or args.interval<0:
        parser.error('seconds/users должны быть >0, interval ≥0')
    base=os.environ.get('BASE_URL','https://localhost:8443')
    customers=[];product=None
    replay_keys=[]
    if args.scenario in ('checkout','replay'):
        from tests.integration.conftest import Api
        setup=Api();seller=setup.login('merchant@demo.local','Demo-Password-2026!')['access_token']
        product=setup.product(seller,stock=1000000)
        customers=[setup.customer() for _ in range(args.users)]
        if args.scenario=='replay':
            replay_keys=[str(uuid.uuid4()) for _ in customers]
            for customer,key in zip(customers,replay_keys): setup.checkout(customer,product,key=key)
        setup.http.close()
    end=time.monotonic()+args.seconds
    def work(index):
        samples=[];preparation_errors=[]
        with httpx.Client(base_url=base,verify=False,timeout=10) as client:
            while time.monotonic()<end:
                headers={}
                if args.scenario in ('checkout','replay'):
                    headers={'Authorization':'Bearer '+customers[index]['token']}
                    if args.scenario=='checkout':
                        try: added_status=client.post('/v1/cart/items',headers=headers,json={'product_id':product['id'],'quantity':1}).status_code
                        except httpx.HTTPError: added_status=0
                        if added_status!=201:
                            preparation_errors.append(added_status);time.sleep(args.interval);continue
                    headers['Idempotency-Key']=replay_keys[index] if args.scenario=='replay' else str(uuid.uuid4())
                started=time.monotonic()
                try:
                    if args.scenario in ('checkout','replay'):
                        response=client.post('/v1/orders',headers=headers,json={'delivery_method':'courier','address_id':customers[index]['address']['id']})
                        status=response.status_code
                        if args.scenario=='replay' and status==201 and response.headers.get('X-Idempotency-Replay')!='true': status=-1
                    else: status=client.get('/v1/products?limit=20').status_code
                except httpx.HTTPError: status=0
                samples.append((1000*(time.monotonic()-started),status))
                time.sleep(args.interval)
        return samples,preparation_errors
    start=time.monotonic()
    with ThreadPoolExecutor(max_workers=args.users) as pool: results=list(pool.map(work,range(args.users)))
    samples=[item for measured,errors in results for item in measured]
    preparation_errors=[status for measured,errors in results for status in errors]
    duration=time.monotonic()-start
    expected=201 if args.scenario in ('checkout','replay') else 200
    values=sorted(t for t,s in samples if s==expected)
    def percentile(q):return values[math.ceil(q*len(values))-1] if values else None
    report=dict(scenario=args.scenario+' through HTTPS gateway',duration_seconds=round(duration,2),users=args.users,interval_seconds=args.interval,requests=len(samples),observed_rps=round(len(samples)/duration,2),errors=sum(s!=expected for t,s in samples),preparation_errors=len(preparation_errors),status_counts=dict(Counter(str(s) for t,s in samples)),latency_population='successful requests; cart preparation excluded',p95_ms=percentile(.95),p99_ms=percentile(.99),platform=platform.platform(),cpu_count=os.cpu_count())
    output=json.dumps(report,indent=2)
    if args.output: Path(args.output).write_text(output+'\n')
    print(output)

if __name__=='__main__': main()
