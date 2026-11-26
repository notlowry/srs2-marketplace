from decimal import Decimal
from typing import Literal, Annotated
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Amount=Annotated[Decimal,Field(gt=0,max_digits=12,decimal_places=2)]
class Model(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)

class Register(Model):
    email:str=Field(min_length=5,max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password:str=Field(min_length=10,max_length=128)
    role:Literal['customer','merchant']='customer'
    store_name:str|None=Field(default=None,min_length=1,max_length=200)
    legal_name:str|None=Field(default=None,min_length=1,max_length=200)
    bin_iin:str|None=Field(default=None,min_length=5,max_length=50)
    @model_validator(mode='after')
    def merchant_fields(self):
        if self.role=='merchant' and not all([self.store_name,self.legal_name,self.bin_iin]): raise ValueError('Для merchant нужны store_name, legal_name, bin_iin')
        return self
class Login(Model):
    email:str=Field(max_length=254)
    password:str=Field(max_length=128)
class Refresh(Model): refresh_token:str=Field(min_length=20,max_length=256)
class Address(Model):
    city:str=Field(min_length=1,max_length=100)
    street:str=Field(min_length=1,max_length=200)
    house:str=Field(min_length=1,max_length=50)
    apartment:str|None=Field(default=None,max_length=50)
    postal_code:str|None=Field(default=None,max_length=30)
    is_default:bool=False
class Product(Model):
    category_id:int=Field(gt=0)
    title:str=Field(min_length=1,max_length=300)
    description:str|None=Field(default=None,max_length=10000)
    price:Amount
    status:Literal['active','draft']='active'
    images:list[str]=Field(default_factory=list,max_length=20)
    attributes:dict[str,str]=Field(default_factory=dict,max_length=30)
class ProductPatch(Model):
    category_id:int|None=Field(default=None,gt=0)
    title:str|None=Field(default=None,min_length=1,max_length=300)
    description:str|None=Field(default=None,max_length=10000)
    price:Amount|None=None
    status:Literal['active','draft','archived']|None=None
    images:list[str]|None=Field(default=None,max_length=20)
    attributes:dict[str,str]|None=Field(default=None,max_length=30)
    @model_validator(mode='after')
    def no_nulls(self):
        if any(getattr(self,k) is None for k in self.model_fields_set if k!='description'): raise ValueError('Поле не может быть null')
        if not self.model_fields_set: raise ValueError('Укажите изменения')
        return self
class CartItem(Model):
    product_id:UUID
    quantity:int=Field(gt=0,le=1000,strict=True)
class Quantity(Model): quantity:int=Field(gt=0,le=1000,strict=True)
class Checkout(Model):
    delivery_method:Literal['courier','pickup']
    address_id:UUID
class Intent(Model): order_id:UUID
class Review(Model):
    product_id:UUID
    order_item_id:UUID
    rating:int=Field(ge=1,le=5,strict=True)
    comment:str|None=Field(default=None,max_length=5000)
class Stock(Model): stock_quantity:int=Field(ge=0,le=10000000,strict=True)
class Webhook(Model):
    url:str=Field(max_length=2048)
    secret:str=Field(min_length=16,max_length=128)
class Payout(Model):
    amount:Amount
    iban:str=Field(pattern=r'^DEMO-KZ-[A-Za-z0-9-]{4,30}$')
class Reason(Model): reason:str=Field(default='Нарушение правил',min_length=1,max_length=500)
class Commission(Model): commission_rate:Decimal=Field(ge=0,le=100,max_digits=5,decimal_places=2)
class Fraud(Model): status:Literal['resolved','blocked']
class Challenge(Model): method:Literal['mock_tok_success','mock_alt_success','mock_tok_fail','mock_tok_fraud']='mock_tok_success'
