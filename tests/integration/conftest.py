from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
import time
import uuid
import httpx
import psycopg
from psycopg.rows import dict_row
import pytest

BASE=os.environ.get('BASE_URL','https://localhost:8443')
PASSWORD='Test-Password-2026!'

def database(domain,role='app'):
    return psycopg.connect(host='postgres',dbname=domain+'_db',user=domain+'_'+role,password=os.environ[f'{domain.upper()}_{role.upper()}_PASSWORD'],row_factory=dict_row,connect_timeout=5)

def eventually(fn,timeout=30):
    end=time.monotonic()+timeout
    last=None
    while time.monotonic()<end:
        try:
            last=fn()
            if last: return last
        except (AssertionError,KeyError): pass
        time.sleep(.25)
    raise AssertionError(f'Условие не выполнено за {timeout}s: {last}')

class Api:
    def __init__(self):
        self.http=httpx.Client(base_url=BASE,verify=False,timeout=25,limits=httpx.Limits(max_connections=150,max_keepalive_connections=100))
        self.success=set()
        self.openapi=self.http.get('/openapi.json').json()
        from pydantic import TypeAdapter
        from services.gateway.responses import MODELS
        self.contracts={name:TypeAdapter(model) for name,model in MODELS.items()}
        # Исходный API не создаёт категории: изолированный fixture миграционной ролью.
        self.category_id=100000+uuid.uuid4().int%1000000000
        with database('catalog','migrator') as c:
            c.execute('INSERT INTO categories VALUES(%s,%s,NULL,10.00)',(self.category_id,'Test '+uuid.uuid4().hex))

    def request(self,method,path,token=None,expect=200,**kwargs):
        headers=kwargs.pop('headers',{})
        if token: headers['Authorization']='Bearer '+token
        response=self.http.request(method,path,headers=headers,**kwargs)
        if expect is not None: assert response.status_code==expect,(method,path,response.status_code,response.text[:500])
        if 200<=response.status_code<300:
            import re
            for template,methods in self.openapi['paths'].items():
                pattern=re.sub(r'\{[^}]+\}',r'[^/]+',template)
                if method.lower() in methods and re.fullmatch(pattern,path.split('?')[0]):
                    self.success.add((method,template))
                    operation=methods[method.lower()]
                    name=next((n for n in self.contracts if operation['operationId'].startswith(n+'_')),None)
                    if name:
                        self.contracts[name].validate_python(response.json())
        return response

    def login(self,email,password=PASSWORD):
        return self.request('POST','/v1/auth/login',json=dict(email=email,password=password)).json()

    def customer(self):
        email='test-'+uuid.uuid4().hex+'@example.invalid'
        user=self.request('POST','/v1/auth/register',json=dict(email=email,password=PASSWORD,role='customer'),expect=201).json()
        session=self.login(email)
        token=session['access_token']
        address=self.request('POST','/v1/users/me/addresses',token,expect=201,json=dict(city='Тест',street='Учебная',house='1',is_default=True)).json()
        return dict(user=user,token=token,address=address,email=email,refresh_token=session['refresh_token'])

    def merchant(self):
        name='test-'+uuid.uuid4().hex
        email=name+'@example.invalid'
        user=self.request('POST','/v1/auth/register',expect=201,json=dict(email=email,password=PASSWORD,role='merchant',store_name=name,legal_name='Учебный продавец',bin_iin='DEMO-'+name)).json()
        return dict(user=user,token=self.login(email)['access_token'],email=email)

    def product(self,token,stock=10,title=None):
        product=self.request('POST','/v1/products',token,expect=201,json=dict(title=title or 'Test '+uuid.uuid4().hex,description='Проверка',category_id=self.category_id,price='100.00',attributes={'color':'black'},images=['https://example.invalid/image.png'])).json()
        self.request('PUT','/v1/merchant/inventory/'+product['id'],token,json={'stock_quantity':stock})
        return product

    def checkout(self,customer,product,quantity=1,key=None,expect=201):
        self.request('POST','/v1/cart/items',customer['token'],expect=201,json={'product_id':product['id'],'quantity':quantity})
        return self.request('POST','/v1/orders',customer['token'],expect=expect,headers={'Idempotency-Key':key or str(uuid.uuid4())},json={'delivery_method':'courier','address_id':customer['address']['id']})

    def pay(self,customer,order,method='mock_tok_success'):
        intent=self.request('POST','/v1/payments/intents',customer['token'],headers={'Idempotency-Key':str(uuid.uuid4())},json={'order_id':order['id']}).json()
        result=self.request('POST',intent['challenge_url'],customer['token'],json={'method':method}).json()
        return intent,result

@pytest.fixture(scope='session')
def api():
    obj=Api()
    yield obj
    obj.http.close()

@pytest.fixture(scope='session')
def admin(api): return api.login('admin@demo.local','Demo-Password-2026!')['access_token']
@pytest.fixture(scope='session')
def seller(api): return api.login('merchant@demo.local','Demo-Password-2026!')['access_token']
@pytest.fixture(scope='session')
def seller2(api): return api.login('merchant2@demo.local','Demo-Password-2026!')['access_token']
