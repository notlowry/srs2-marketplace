"""Compose — JSON является подмножеством YAML; секреты только env-подстановки."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
common = dict(MALLOC_ARENA_MAX='2', INTERNAL_API_KEY='${INTERNAL_API_KEY}', JWT_SECRET='${JWT_SECRET}', ENCRYPTION_KEY='${ENCRYPTION_KEY}', REDIS_URL='redis://redis:6379/0', KAFKA_BOOTSTRAP='kafka:9092', ES_URL='http://elasticsearch:9200')
health = dict(interval='20s', timeout='15s', retries=15, start_period='30s', start_interval='10s')
build = dict(context='.', dockerfile='Dockerfile')
services = {
 'postgres': dict(image='postgres:17.6-bookworm@sha256:f3bd19c606e442c3d7bdfa8002e03fe260a1023351e0ea4598032022b68dd6e3', environment={'POSTGRES_PASSWORD': '${POSTGRES_PASSWORD}'}, command=['postgres','-c','max_connections=200'], volumes=['pg_data:/var/lib/postgresql/data'], healthcheck=dict(test=['CMD-SHELL', 'pg_isready -U postgres'], **health), mem_limit='768m'),
 'redis': dict(image='redis:7.4.5-alpine@sha256:bb186d083732f669da90be8b0f975a37812b15e913465bb14d845db72a4e3e08', command=['redis-server', '--appendonly', 'yes', '--appendfsync', 'everysec', '--maxmemory', '192mb', '--maxmemory-policy', 'noeviction'], volumes=['redis_data:/data'], healthcheck=dict(test=['CMD', 'redis-cli', 'ping'], **health), mem_limit='256m'),
 'redis-replica': dict(image='redis:7.4.5-alpine@sha256:bb186d083732f669da90be8b0f975a37812b15e913465bb14d845db72a4e3e08', command=['redis-server', '--replicaof', 'redis', '6379', '--appendonly', 'yes', '--maxmemory', '192mb'], volumes=['redis_replica:/data'], depends_on={'redis': {'condition': 'service_healthy'}}, healthcheck=dict(test=['CMD','redis-cli','ping'], **health), mem_limit='256m'),
 'kafka': dict(image='apache/kafka:3.9.1@sha256:4ceccc577f03f51f6af8dbfda55194d0d892f4fa7913ffbded567ce3895622ed', environment={'KAFKA_NODE_ID': '1', 'KAFKA_PROCESS_ROLES': 'broker,controller', 'KAFKA_LISTENERS': 'PLAINTEXT://:9092,CONTROLLER://:9093', 'KAFKA_ADVERTISED_LISTENERS': 'PLAINTEXT://kafka:9092', 'KAFKA_CONTROLLER_LISTENER_NAMES': 'CONTROLLER', 'KAFKA_LISTENER_SECURITY_PROTOCOL_MAP': 'CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT', 'KAFKA_CONTROLLER_QUORUM_VOTERS': '1@kafka:9093', 'KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR': '1', 'KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR': '1', 'KAFKA_TRANSACTION_STATE_LOG_MIN_ISR': '1', 'KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS': '0', 'KAFKA_LOG_DIRS': '/var/lib/kafka/data', 'KAFKA_HEAP_OPTS': '-Xms256m -Xmx384m', 'CLUSTER_ID': 'MkU3OEVBNTcwNTJENDM2Qk'}, volumes=['kafka_data:/var/lib/kafka/data'], healthcheck=dict(test=['CMD-SHELL', "KAFKA_HEAP_OPTS='-Xms16m -Xmx64m' /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list >/dev/null"], **health), mem_limit='768m'),
 'elasticsearch': dict(image='elasticsearch:8.17.10@sha256:b3de9d0a05f0839c9f3d6881429bf0b6c3bef0a2ca0c3df80fa819d1f4d10be4', environment={'discovery.type': 'single-node', 'xpack.security.enabled': 'false', 'ES_JAVA_OPTS': '-Xms256m -Xmx256m', 'cluster.name': 'srs2-marketplace'}, volumes=['es_data:/usr/share/elasticsearch/data'], healthcheck=dict(test=['CMD-SHELL', 'curl -fsS http://localhost:9200/_cluster/health >/dev/null'], **health), mem_limit='768m'),
 'mongo': dict(image='mongo:8.0.13@sha256:cf340b1e5283843c63eb12999922f20c463ae31285f746d30f05dcc21cd1d47c', environment={'MONGO_INITDB_ROOT_USERNAME': 'notification', 'MONGO_INITDB_ROOT_PASSWORD': '${MONGO_PASSWORD}'}, command=['mongod','--wiredTigerCacheSizeGB','0.25'], volumes=['mongo_data:/data/db'], healthcheck=dict(test=['CMD-SHELL', 'mongosh --quiet --eval "db.adminCommand({ping:1})"'], **health), mem_limit='512m'),
 'migrate': dict(build=build, image='srs2-marketplace-app:0.1.0', user='10001', command=['python','-m','scripts.migrate'], env_file=['.env'], depends_on={'postgres': {'condition':'service_healthy'}}, restart='on-failure'),
}
for domain in ['auth', 'merchant', 'catalog', 'inventory', 'order', 'payment', 'audit', 'admin_bff', 'notification']:
    name = domain.replace('_','-')
    env = dict(common, SERVICE=domain)
    if domain not in ['admin_bff','notification']:
        env['DATABASE_URL'] = f'postgresql://{domain}_app:${{{domain.upper()}_APP_PASSWORD}}@postgres:5432/{domain}_db'
    if domain in ['payment','order']:
        env.update(BANK_SECRET='${BANK_SECRET}', LOGISTICS_SECRET='${LOGISTICS_SECRET}')
    if domain == 'notification':
        env.update(MONGO_URL='mongodb://notification:${MONGO_PASSWORD}@mongo:27017/?authSource=admin', WEBHOOK_BACKOFF_SECONDS='${WEBHOOK_BACKOFF_SECONDS:-169}', WEBHOOK_WINDOW_SECONDS='${WEBHOOK_WINDOW_SECONDS:-86400}', WEBHOOK_MAX_ATTEMPTS='${WEBHOOK_MAX_ATTEMPTS:-10}')
    deps = {s: {'condition':'service_healthy'} for s in ['redis','kafka']}
    deps['migrate'] = {'condition':'service_completed_successfully'}
    if domain == 'catalog': deps['elasticsearch'] = {'condition':'service_healthy'}
    if domain == 'notification': deps['mongo'] = {'condition':'service_healthy'}
    services[name] = dict(build=build, image='srs2-marketplace-app:0.1.0', environment=env, depends_on=deps, healthcheck=dict(test=['CMD','python','-m','scripts.health'], **health), mem_limit='384m' if domain=='auth' else '256m')
for domain,name in [('mock_bank','mock-bank'),('mock_crm','mock-merchant-crm'),('mock_logistics','mock-logistics')]:
    services[name] = dict(build=build, image='srs2-marketplace-app:0.1.0', user='0', command=['python','-m','services.mocks'], environment=dict(SERVICE=domain, BANK_SECRET='${BANK_SECRET}', LOGISTICS_SECRET='${LOGISTICS_SECRET}', DEMO_CONTROL_KEY='${DEMO_CONTROL_KEY}', INTERNAL_API_KEY='${INTERNAL_API_KEY}'), volumes=[f'{domain}_data:/data'], healthcheck=dict(test=['CMD','python','-c',"import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"], **health), mem_limit='160m')
services['gateway'] = dict(build=build, image='srs2-marketplace-app:0.1.0', user='0', command=['python','-m','services.gateway.main'], environment=dict(common, SERVICE='gateway', RATE_CAPACITY='${RATE_CAPACITY:-2000}', RATE_REFILL='${RATE_REFILL:-1000}', SENSITIVE_LIMIT='${SENSITIVE_LIMIT:-1000}', BANK_SECRET='${BANK_SECRET}', LOGISTICS_SECRET='${LOGISTICS_SECRET}'), ports=['127.0.0.1:${GATEWAY_PORT:-8443}:8443'], volumes=['./certs:/app/certs:ro','kyc_files:/app/uploads'], depends_on={s:{'condition':'service_healthy'} for s in ['auth','merchant','catalog','inventory','order','payment','admin-bff','mock-bank','mock-logistics','mock-merchant-crm','audit','notification']}, healthcheck=dict(test=['CMD','python','-c',"import ssl,urllib.request; urllib.request.urlopen('https://localhost:8443/health',context=ssl._create_unverified_context())"], **health), mem_limit='256m')
services['seed'] = dict(build=build,image='srs2-marketplace-app:0.1.0', command=['python','-m','scripts.seed'], environment=common, depends_on={s:{'condition':'service_healthy'} for s in ['auth','merchant','catalog','inventory']}, restart='on-failure')
services['tests'] = dict(build=build,image='srs2-marketplace-app:0.1.0',user='0',command=['pytest','-q','tests/integration','--junitxml=/app/artifacts/integration.xml'],env_file=['.env'],environment=dict(common, BASE_URL='https://gateway:8443', MONGO_URL='mongodb://notification:${MONGO_PASSWORD}@mongo:27017/?authSource=admin'),volumes=['./artifacts/public:/app/artifacts'],depends_on={'gateway':{'condition':'service_healthy'},'seed':{'condition':'service_completed_successfully'}},profiles=['test'])
services['maintenance'] = dict(build=build,image='srs2-marketplace-app:0.1.0',command=['python','-m','scripts.maintenance'],env_file=['.env'],depends_on={'migrate':{'condition':'service_completed_successfully'}},mem_limit='128m')
for name,svc in services.items():
    if svc.get('image')=='srs2-marketplace-app:0.1.0' and name!='auth':
        svc.pop('build',None)
        svc['pull_policy']='never'
    svc.setdefault('networks',['private'])
    svc.setdefault('restart','unless-stopped')
    svc.setdefault('logging',dict(driver='json-file',options={'max-size':'10m','max-file':'3'}))
services['frontend'] = dict(build=dict(context='./frontend', dockerfile='Dockerfile'), image='srs2-marketplace-frontend:1.0.0', networks=['private'], mem_limit='64m', restart='unless-stopped', logging=dict(driver='json-file',options={'max-size':'5m','max-file':'2'}))
services['seed-frontend'] = dict(image='srs2-marketplace-app:0.1.0',command=['python','-m','scripts.seed_frontend'],environment={'BASE_URL':'https://gateway:8443'},depends_on={'gateway':{'condition':'service_healthy'},'seed':{'condition':'service_completed_successfully'}},networks=['private'],mem_limit='160m',restart='on-failure',pull_policy='never',logging=dict(driver='json-file',options={'max-size':'5m','max-file':'2'}))
services['gateway']['depends_on']['frontend'] = {'condition':'service_healthy'}
services['gateway']['networks']=['private','edge']
volumes = ['pg_data','redis_data','redis_replica','kafka_data','es_data','mongo_data','mock_bank_data','mock_crm_data','mock_logistics_data','kyc_files']
(root/'docker-compose.yml').write_text(json.dumps(dict(name='srs2-marketplace',services=services,networks={'private':{'internal':True},'edge':{}},volumes={v:{} for v in volumes}),indent=2)+'\n')
