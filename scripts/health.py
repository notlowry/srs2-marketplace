import grpc
import os
from grpc_health.v1 import health_pb2, health_pb2_grpc
channel = grpc.insecure_channel('localhost:50051')
reply = health_pb2_grpc.HealthStub(channel).Check(health_pb2.HealthCheckRequest(),timeout=3)
assert reply.status == health_pb2.HealthCheckResponse.SERVING
if os.environ.get('DATABASE_URL'):
    import psycopg
    with psycopg.connect(os.environ['DATABASE_URL'],connect_timeout=2) as c: c.execute('SELECT 1')
