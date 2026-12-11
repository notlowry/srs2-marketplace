"""Идемпотентные синтетические данные через API владельцев доменов."""
import uuid
from shared.core import Context, uid
from shared.rpc import call

PASSWORD='Demo-Password-2026!'
def identifier(name): return str(uuid.uuid5(uuid.NAMESPACE_DNS,'srs2-marketplace:'+name))

def main():
    ctx=Context(trace_id=uid())
    merchants=[]
    for name,role in [('customer','customer'),('merchant','merchant'),('merchant2','merchant'),('pending','merchant'),('admin','admin')]:
        payload=dict(id=identifier(name),email=name+'@demo.local',password=PASSWORD,role=role)
        if role=='merchant': payload.update(store_name={'merchant':'Рядом Техника','merchant2':'Дом и свет','pending':'Новая мастерская'}[name],legal_name='Учебный продавец '+name,bin_iin='DEMO-'+name)
        user=call('auth','seed',payload,ctx)
        if role=='merchant':
            profile=call('merchant','provision',dict(user_id=user['id'],store_name=payload['store_name'],legal_name=payload['legal_name'],bin_iin=payload['bin_iin']),ctx)
            if name!='pending':
                profile=call('merchant','seed_active',{'user_id':user['id']},ctx)
                merchants.append(profile['id'])
    for name,title,price,status,stock,mid,cat in [('flash','Flash Sale 50','100.00','active',50,merchants[0],1),('phone','Учебный телефон','15000.00','active',100,merchants[0],1),('lamp','Учебная лампа','2500.00','active',100,merchants[1],2),('draft','Черновик','200.00','draft',10,merchants[0],1),('blocked','Заблокированный пример','300.00','blocked',10,merchants[0],1)]:
        product_id=identifier(name)
        call('catalog','seed',dict(id=product_id,merchant_id=mid,title=title,description='Синтетические учебные данные',price=price,status=status,category_id=cat),ctx)
        call('inventory','seed',dict(product_id=product_id,stock_quantity=stock),ctx)
        print(f'{name}: {product_id}',flush=True)
    print('Seed выполнен через gRPC; ранее существовавшие остатки и учётные записи сохранены.',flush=True)

if __name__=='__main__': main()
