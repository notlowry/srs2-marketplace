import os
import grpc
from proto import marketplace_pb2 as pb, marketplace_pb2_grpc as stubs
from shared.core import Context, Error, dumps
import json

NAMES = {'auth':'Auth', 'merchant':'Merchant', 'catalog':'Catalog', 'inventory':'Inventory', 'order':'Order', 'payment':'Payment', 'admin_bff':'AdminBff'}
_stubs = {}

def call(service, operation, payload=None, ctx=None, timeout=8):
    ctx = ctx or Context()
    if service not in _stubs:
        channel = grpc.insecure_channel(service.replace('_', '-') + ':50051', options=[('grpc.max_receive_message_length', 8*1024*1024)])
        _stubs[service] = getattr(stubs, NAMES[service] + 'Stub')(channel)
    try:
        response = _stubs[service].Execute(pb.Request(operation=operation, payload_json=dumps(payload or {}), access_token=ctx.token, trace_id=ctx.trace_id, idempotency_key=ctx.key), timeout=timeout, metadata=(('x-api-key', os.environ['INTERNAL_API_KEY']), ('x-caller', os.environ.get('SERVICE','seed'))))
    except grpc.RpcError as e:
        raise Error(503, f'Сервис {service} недоступен: {e.code().name}')
    body = json.loads(response.payload_json)
    if response.status >= 400:
        raise Error(response.status, body.get('detail', 'Ошибка сервиса'))
    return body
