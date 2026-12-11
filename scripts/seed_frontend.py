# coding: utf-8
"""Дополнительная витрина через настоящий Gateway; повтор сохраняет данные."""
import os
import httpx

PASSWORD = 'Demo-Password-2026!'
PRODUCTS = [
    ('merchant','quiet','Наушники Quiet','Беспроводные наушники с мягкими амбушюрами. До 30 часов музыки, складная конструкция и удобное управление.', '18990.00',1,24,'headphones',{'color':'green','connection':'bluetooth'}),
    ('merchant','keys','Клавиатура Forma','Компактная беспроводная клавиатура для спокойного рабочего места. Тихие клавиши и удобная раскладка.', '12900.00',1,15,'keyboard',{'color':'white','connection':'bluetooth'}),
    ('merchant','sound','Колонка Mono','Портативная колонка с мягким объёмным звуком. Подойдёт для дома, кухни и рабочего стола.', '8900.00',1,18,'speaker',{'color':'green','connection':'bluetooth'}),
    ('merchant','phone','Смартфон Line','Учебная модель смартфона: яркий экран, ёмкий аккумулятор и лаконичный корпус.', '79900.00',1,9,'phone',{'color':'green','memory':'128 GB'}),
    ('merchant2','light','Настольная лампа Sora','Мягкий тёплый свет для вечернего чтения. Регулируемое направление и устойчивая подставка.', '6490.00',2,32,'lamp',{'color':'beige','material':'metal'}),
    ('merchant2','tea','Чайник Daily','Электрический чайник объёмом 1,7 л. Удобная ручка, съёмная крышка и спокойный зелёный цвет.', '11900.00',2,11,'kettle',{'color':'green','volume':'1.7 L'}),
    ('merchant2','seat','Кресло Loft','Мягкое кресло с деревянными ножками. Компактная форма для небольшой гостиной или уголка чтения.', '45900.00',2,5,'chair',{'color':'beige','material':'fabric'}),
    ('merchant2','bag','Рюкзак Weekday','Лёгкий городской рюкзак с отдельным карманом для ноутбука. Практичный спутник на каждый день.', '15900.00',2,20,'backpack',{'color':'green','volume':'18 L'}),
]

def main():
    with httpx.Client(base_url=os.environ.get('BASE_URL','https://gateway:8443'),verify=False,timeout=30) as c:
        for seller in ('merchant','merchant2'):
            r=c.post('/v1/auth/login',json={'email':seller+'@demo.local','password':PASSWORD});r.raise_for_status()
            headers={'Authorization':'Bearer '+r.json()['access_token']}
            existing=[]
            offset=0
            while True:
                r=c.get('/v1/merchant/products',headers=headers,params={'limit':100,'offset':offset});r.raise_for_status()
                batch=r.json();existing.extend(batch)
                if len(batch)<100:break
                offset+=100
            for account,slug,title,description,price,category,stock,image,attributes in PRODUCTS:
                if account!=seller:continue
                marker='frontend-demo-v1:'+slug
                found=next((p for p in existing if p['attributes'].get('demo')==marker),None)
                if not found:
                    r=c.post('/v1/products',headers=headers,json=dict(title=title,description=description,price=price,category_id=category,images=['/images/'+image+'.svg'],attributes=dict(attributes,demo=marker,showcase="ryadom")))
                    r.raise_for_status();found=r.json()
                if found['attributes'].get('showcase')!='ryadom':
                    r=c.patch('/v1/products/'+found['id'],headers=headers,json={'attributes':dict(found['attributes'],showcase='ryadom')});r.raise_for_status()
                r=c.get('/v1/merchant/inventory/'+found['id'],headers=headers)
                if r.status_code==404:
                    r=c.put('/v1/merchant/inventory/'+found['id'],headers=headers,json={'stock_quantity':stock});r.raise_for_status()
                else:r.raise_for_status()
                print(title+': сохранён товар и существующий остаток',flush=True)
    print('Витрина готова. Существующие товары, цены и остатки не перезаписывались.',flush=True)

if __name__=='__main__':main()
