# coding: utf-8
"""Дополнительные UI чтения через реальный HTTPS Gateway и доменные gRPC."""
from .conftest import Api

def test_frontend_reads_rbac_and_ownership(admin,seller,seller2):
    api=Api()
    try:
        customer=api.customer()
        product=api.product(seller,stock=7)
        pid=product['id']
        categories=api.request('GET','/v1/categories').json()
        assert any(c['id']==api.category_id for c in categories)
        assert api.request('GET',f'/v1/products/{pid}/availability').json()=={'available_quantity':7}
        assert api.request('GET',f'/v1/products/{pid}/reviews').json()==[]
        store=api.request('GET','/v1/merchants/'+product['merchant_id']).json()
        assert set(store)=={'id','store_name','status'}
        profile=api.request('GET','/v1/merchant/profile',seller).json()
        assert profile['id']==product['merchant_id']
        assert all(p['merchant_id']==profile['id'] for p in api.request('GET','/v1/merchant/products?limit=100',seller).json())
        assert api.request('GET','/v1/merchant/inventory/'+pid,seller).json()['stock_quantity']==7
        api.request('GET','/v1/merchant/inventory/'+pid,seller2,expect=403)
        api.request('GET','/v1/merchant/documents',seller)
        for path in ['/v1/merchant/profile','/v1/merchant/products','/v1/merchant/inventory/'+pid,'/v1/merchant/documents']:
            api.request('GET',path,expect=401)
            api.request('GET',path,customer['token'],expect=403)
        for path in ['/v1/admin/products','/v1/admin/reviews']:
            api.request('GET',path,admin)
            api.request('GET',path,seller,expect=403)
            api.request('GET',path,customer['token'],expect=403)
            api.request('GET',path,expect=401)
        api.request('PATCH','/v1/products/'+pid,seller,json={'status':'archived'})
        api.request('GET',f'/v1/products/{pid}/availability',expect=404)
        api.request('GET',f'/v1/products/{pid}/reviews',expect=404)
    finally:api.http.close()
