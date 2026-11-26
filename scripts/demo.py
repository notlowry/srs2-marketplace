"""Полный воспроизводимый клиентский сценарий через HTTPS Gateway."""
import json
import os
import sys
import time
import uuid
import httpx

def main():
    client=httpx.Client(base_url=os.environ.get('BASE_URL','https://localhost:8443'),verify=False,timeout=20)
    def req(method,path,token=None,**kw):
        headers=kw.pop('headers',{})
        if token: headers['Authorization']='Bearer '+token
        r=client.request(method,path,headers=headers,**kw);r.raise_for_status();return r.json()
    def login(name):return req('POST','/v1/auth/login',json={'email':name+'@demo.local','password':'Demo-Password-2026!'})['access_token']
    customer=login('customer');merchant=login('merchant')
    address=req('POST','/v1/users/me/addresses',customer,json={'city':'Алматы','street':'Учебная','house':'1'})
    product=req('POST','/v1/products',merchant,json={'title':'Демо '+uuid.uuid4().hex[:8],'category_id':1,'price':'15000.00','attributes':{'color':'black'}})
    req('PUT','/v1/merchant/inventory/'+product['id'],merchant,json={'stock_quantity':5})
    req('POST','/v1/cart/items',customer,json={'product_id':product['id'],'quantity':1})
    order=req('POST','/v1/orders',customer,headers={'Idempotency-Key':str(uuid.uuid4())},json={'delivery_method':'courier','address_id':address['id']})
    intent=req('POST','/v1/payments/intents',customer,headers={'Idempotency-Key':str(uuid.uuid4())},json={'order_id':order['id']})
    req('POST',intent['challenge_url'],customer,json={'method':'mock_tok_success'})
    for _ in range(100):
        order=req('GET','/v1/orders/'+order['id'],customer)
        if order['status']=='paid':break
        time.sleep(.2)
    assert order['status']=='paid',order['status']
    req('POST','/v1/merchant/orders/'+order['id']+'/confirm',merchant)
    shipment=req('POST','/v1/merchant/orders/'+order['id']+'/dispatch',merchant)
    req('POST','/v1/mock-logistics/'+shipment['shipment_id']+'/deliver',merchant)
    review=req('POST','/v1/reviews',customer,json={'product_id':product['id'],'order_item_id':next(i['id'] for i in order['items'] if i['product_id']==product['id']),'rating':5,'comment':'Демо завершено'})
    order=req('GET','/v1/orders/'+order['id'],customer)
    print(json.dumps(dict(order_id=order['id'],status=order['status'],history=[h['status'] for h in order['history']],payment_id=intent['id'],review_id=review['id']),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
