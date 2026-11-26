from concurrent import futures
import importlib
import json
import os
import subprocess
import time
import grpc
from grpc_health.v1 import health, health_pb2, health_pb2_grpc
from psycopg import IntegrityError, OperationalError
from proto import marketplace_pb2 as pb, marketplace_pb2_grpc as stubs
from shared.core import Context, Error, dumps, record, trace, uid
from shared.rpc import NAMES

class Servicer:
    def __init__(self, handler): self.handler = handler

    def Execute(self, request, context):
        metadata = dict(context.invocation_metadata())
        import hmac
        if not hmac.compare_digest(metadata.get('x-api-key',''), os.environ['INTERNAL_API_KEY']):
            context.abort(grpc.StatusCode.UNAUTHENTICATED, 'Service credential required')
        ctx = Context(request.access_token, request.trace_id or uid(), request.idempotency_key, metadata.get('x-caller',''))
        marker = trace.set(ctx.trace_id)
        try:
            body = self.handler(request.operation, json.loads(request.payload_json), ctx)
            return pb.Reply(status=200, payload_json=dumps(body))
        except Error as e:
            if e.status>=500: record('rpc_rejected',operation=request.operation,detail=e.message)
            return pb.Reply(status=e.status, payload_json=dumps({'detail':e.message}))
        except IntegrityError:
            return pb.Reply(status=409, payload_json=dumps({'detail':'Конфликт ограничений данных'}))
        except (OperationalError, TimeoutError) as e:
            record('storage_error',operation=request.operation,error_type=type(e).__name__)
            return pb.Reply(status=503, payload_json=dumps({'detail':'Хранилище временно недоступно'}))
        except Exception as e:
            record('rpc_error', operation=request.operation, error_type=type(e).__name__)
            import traceback
            traceback.print_exc()
            return pb.Reply(status=500, payload_json=dumps({'detail':'Внутренняя ошибка'}))
        finally:
            trace.reset(marker)

def main():
    service = os.environ['SERVICE']
    worker = None
    if service != 'admin_bff':
        worker = subprocess.Popen(['python','-m','shared.worker'])
    if service in ('notification','audit'):
        handler = lambda op, data, ctx: {'status':'ok'}
    else:
        handler = importlib.import_module(f'services.{service}.domain').handle
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=128))
    if service in NAMES:
        getattr(stubs, 'add_' + NAMES[service] + 'Servicer_to_server')(Servicer(handler), server)
    hs = health.HealthServicer()
    health_pb2_grpc.add_HealthServicer_to_server(hs, server)
    hs.set('', health_pb2.HealthCheckResponse.SERVING)
    server.add_insecure_port('[::]:50051')
    server.start()
    record('grpc_started', port=50051)
    try:
        while True:
            time.sleep(2)
            if worker is not None and worker.poll() is not None:
                raise RuntimeError('Worker exited')
    finally:
        if worker: worker.terminate()
        server.stop(2)

if __name__ == '__main__': main()
