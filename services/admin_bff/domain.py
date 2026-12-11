from shared.core import Error
from shared.rpc import call

ROUTES={'approve':('merchant','approve'),'pending':('merchant','pending'),'block_product':('catalog','block'),'commission':('catalog','commission'),'block_user':('auth','block'),'fraud_alerts':('payment','fraud_alerts'),'resolve_fraud':('payment','resolve_fraud'),'hide_review':('catalog','hide')}
ROUTES.update(admin_products=('catalog','admin_products'),admin_reviews=('catalog','admin_reviews'))

def handle(op,p,ctx):
    ctx.identity('admin')
    if op not in ROUTES: raise Error(404,'Неизвестная операция Admin BFF')
    service,operation=ROUTES[op]
    return call(service,operation,p,ctx)
