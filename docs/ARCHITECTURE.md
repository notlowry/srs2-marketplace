# Реализуемая топология

Источник: HLD СРС1, стр. 10–14. Каждый домен — отдельный gRPC процесс и контейнер. Для публикации outbox и чтения Kafka контейнер запускает второй Python процесс своего домена. Общие библиотеки содержат транспорт/конфигурацию, а SQL и бизнес-логика принадлежат владельцу БД. Gateway и Admin BFF SQL-подключений не имеют.

```mermaid
flowchart TD
  customer[Покупатель: Web / Swagger / API] -->|HTTPS JSON TLS1.3| gateway
  merchant_ui[Продавец: Web / Swagger / API] -->|HTTPS JSON| gateway
  admin_ui[Администратор: Web / Swagger / API] -->|HTTPS JSON| gateway
  gateway -->|HTTP GET: HTML, CSS, JS, SVG| frontend[Nginx: React SPA без БД]
  gateway[Gateway: JWT, API key, два Redis лимита, idempotency] -->|gRPC| auth
  gateway -->|gRPC| merchant
  gateway -->|gRPC| catalog
  gateway -->|gRPC| order
  gateway -->|gRPC| inventory
  gateway -->|gRPC| payment
  gateway -->|gRPC| admin_bff[Admin BFF без БД]
  admin_bff -. KYC .-> merchant
  admin_bff -. Модерация и комиссии .-> catalog
  admin_bff -. Блокировка .-> auth
  admin_bff -. Фрод .-> payment
  order[Order / Cart / Saga] -->|Адрес| auth
  order -->|Актуальная карточка и комиссия| catalog
  order -->|Reserve / confirm / release| inventory
  order -->|Компенсация refund| payment
  auth[Auth] -->|Provision profile| merchant[Merchant]
  inventory[Inventory] -->|Владелец товара| catalog[Catalog / Search]
  inventory -->|KYC / merchant| merchant
  catalog -->|Merchant / KYC| merchant
  catalog -->|Доставленная позиция| order
  payment[Payment] -->|Order snapshot, владелец, резерв| order
  payment -->|HTTP, bounded concurrency, breaker| bank[Mock bank / 3DS]
  order -->|HTTP, idempotent shipment| logistics[Mock logistics]
  gateway -->|Proxy synthetic challenge| bank
  gateway -->|Подписанный delivery callback| order
  notification[Notification / Webhook] -. URL и AES secret по gRPC .-> merchant
  notification -->|HMAC, durable retry| crm[Mock merchant CRM]
  auth --> auth_db[(Auth PostgreSQL)]
  merchant --> merchant_db[(Merchant PostgreSQL)]
  catalog --> catalog_db[(Catalog PostgreSQL)]
  catalog --> elastic[(Elasticsearch)]
  order --> order_db[(Order PostgreSQL)]
  inventory --> inventory_db[(Inventory PostgreSQL)]
  inventory --> redis[(Redis AOF + replica)]
  gateway --> redis
  catalog --> redis
  payment --> payment_db[(Payment PostgreSQL)]
  notification --> mongo[(Notification Log MongoDB)]
  auth --> kafka[Apache Kafka]
  merchant --> kafka
  catalog <--> kafka
  inventory <--> kafka
  order <--> kafka
  payment <--> kafka
  kafka --> notification
  kafka --> audit[Audit]
  audit --> audit_db[(Append-only Audit PostgreSQL)]
```

Дополнительные бизнес-проверки к исходному HLD: Auth→Merchant для регистрации; Inventory/Catalog→Merchant для KYC; Inventory→Catalog для ownership; Catalog→Order для отзывов; Payment→Order для серверной суммы; Order→Payment для компенсирующего возврата; Order→mock logistics. Граф содержит обратные направления на уровне сервисов, но цепочки конкретных RPC не рекурсивны: `Payment.intent→Order.payment_order→Inventory.valid` не вызывает Payment; `Catalog.review→Order.review_item` не вызывает Catalog; `Order.consume(payment.succeeded)→Payment.refund` не вызывает Order. Все вызовы имеют deadline 8 s; банк — timeout 2 s.

Публичен только `127.0.0.1:8443`; хранилища и gRPC не публикуют host ports. Частная Compose network имеет `internal: true`. Контейнеры соседних лабораторных не используются и не модифицируются.

Расширение12.12.2026: frontend — внутренний Nginx8080 (64MiB), React/TypeScript/Vite/Router. Node используется только при сборке. Gateway отдаёт статику и SPA через тот же TLS1.3 origin; UI обращается только к /v1 Gateway, Swagger сохраняется на /docs. Десять дополнительных GET используют существующие gRPC владельцев, административные чтения — через Admin BFF. Новых БД и изменений35исходных операций нет. seed-frontend запускается после готовности Gateway и обычного seed, сохраняет имеющиеся данные. Подробности авторизации и ограничений — [DECISIONS](DECISIONS.md). SVG/PNG академического отчёта сохраняют зафиксированный backend этап; предложение добавить frontend к отчёту вынесено отдельно в [дополнение](FRONTEND_REPORT_ADDENDUM.md).

Протокол protobuf содержит отдельный service для каждого домена и общий Request/Reply с operation и JSON payload. Схемы REST строго проверяет Pydantic (extra=forbid), Decimal не преобразуется в protobuf double. Это минимальный общий контракт реального gRPC/HTTP2; детализацию protobuf по каждому DTO можно развивать без изменения 35 REST путей. Service key передаётся только metadata, пользователь — подписанный JWT; роль из HTTP headers не доверяется.

Kafka topics перечислены в `shared/worker.py`. У каждого подписчика своя consumer group. Producer ждёт broker acknowledgement; outbox помечается только после него. Manual offsets commit следует за локальной транзакцией inbox/side effect. Повтор индексации перезаписывает один документ и пересчитывает агрегат отзывов из truth, поэтому не удваивает рейтинг. Order подтверждает Inventory при обработке payment.succeeded; Inventory также читает Kafka в отдельной группе и хранит inbox, но состояние резерва изменяет RPC оркестратора. Merchant gross/commission первоначально pending; баланс становится доступен только после события оплаченного заказа. Это исключает вывод до компенсации истёкшего резерва.

Notification сначала сохраняет доставку в Mongo с unique event+merchant+subscription, затем подтверждает offset. Scheduler использует lease, хранит попытки/следующее время в Mongo, останавливается только на 200 либо после 10 попыток/24h. Смена подписки отменяет старые незавершённые доставки. URL строго разрешён только для внутренней mock CRM; production allowlist нужно расширять с DNS/IP validation, не отключая защиту.

Исходная транскрипция полей находится в `docs/schema.json`. Полные физические DBML по семи БД находятся в `docs/erd/`. Фактический физический экспорт делает `scripts/export_schema.py`: включает дополнительные таблицы/registry/constraints. Исходные PNG остаются приватными. Общие логические ссылки приведены в `docs/erd/logical.dbml`.


## Визуальные схемы

[HLD](diagrams/hld.svg) и [общая логическая ERD](diagrams/logical-erd.svg) отражают локальный стенд. Обзор HLD группирует семь отдельных gRPC-процессов; полный граф RPC приведён выше. Логические UUID-ссылки показаны пунктиром. Семь схем полей с PK/FK находятся в `diagrams/*-erd.svg`; дополнительные технические таблицы полностью представлены в физических DBML.

## Исходный расчёт мощности

Источник: СРС1 стр. 6–10, формулы Word. DAU=2 млн; 3 сессии/день; 15 вызовов/сессию; peak factor=5. Итого 6 млн сессий и 90 млн запросов/день, 1041.6 среднего RPS, 5208 пикового, округлённые 1000/5200 RPS. NFR2 отдельно задаёт autoscale до 5000 RPS; обе цифры сохранены.

Конверсия 10% даёт 600 тыс. заказов/день. Запись 2.5 KB +50%=3.75 KB: 2.25 GB/день, 67.5 GB/месяц, 821.25 GB/год ≈0.82 TB без реплик и backup.

Обмен 12 KB: 5200×12=62.4 MB/s=499.2 Mbit/s; ×1.5=748.8 Mbit/s. Средняя полоса ≈100 Mbit/s, требуется канал 1 Gbps.

Redis TTL24h; 10% модификаций=9 млн записей по 3 KB. Исходная оценка 25.7 GB +4 GB=29.7 GB; ×1.3=38.6≈39 GB. В исходнике смешаны десятичные и двоичные единицы; здесь сохранён его расчёт. 6 узлов (3 master +3 replica) по32 GB, полезная ёмкость96 GB.

App node8vCPU/16GB:600RPS; CPU60%→360RPS; 5200/360→15узлов минимум; 18 узлов по6 в3AZ. При потере AZ 12узлов,433RPS/узел≈72% CPU аварийно, при целевом steady CPU<70%. PG primary+2replicas по32vCPU/128GB; Redis6×4vCPU/32GB; Gateway3×4vCPU/8GB. Всего30серверов без Kafka/ES/Mongo. На Mac такая конфигурация не разворачивается.

NFR1: checkout p95<150ms,p99<300ms при1000RPS. NFR2: SLA≥99.99%,autoscale5000RPS,CPU<70%. NFR3: replay<50ms,TTL24h. NFR4: PCI DSS Level1 как production цель; local TLS1.3,AES-256-GCM,synthetic tokenization. NFR5: at-least-once,24h,max10до200. NFR6:RPO0,3AZ synchronous,RTO<30s. NFR7:Trace-ID,immutable audit3года.

CP: Order/Inventory/Payment отклоняют запись при недоступной truth БД. Catalog/reviews/Notification допускают eventual consistency. Локальный single-node запуск не доказывает поведение при реальном network partition, SLA, Multi-AZ или сертификацию PCI.

## Дополнительная инфраструктура и границы локальной приёмки

CODEX_TASK.md §7 прямо разрешает primary fallback Catalog, отдельные необязательные инфраструктурные профили и документированный deployment вместо 30 production-серверов на Mac. Эти исключения не отменяют 15 FR, 35 API или реальные хранилища: они реализованы в основном Compose.

## Проверенный профиль PostgreSQL hot standby

```sh
python3 scripts/setup.py
docker compose -f docker-compose.yml -f docker-compose.replica.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.replica.yml up -d --build
python3 scripts/verify_replica.py
```

Профиль добавляет native ARM64 PostgreSQL той же закреплённой версии, отдельный named volume и LOGIN/REPLICATION роль. Начальный `pg_basebackup --write-recovery-conf` выполняется только для пустого тома; пароль находится в приватном `.pgpass`, без вывода в stdout. Host ports не добавляются. Standby получает `max_connections=200`, как primary; меньшее значение PostgreSQL не допускает при recovery. Для нового тома явно устанавливаются права 0700.

Catalog направляет только display reads через `read_db()`. Перед чтением сравнивается replay LSN standby с текущим LSN primary. Если standby отстаёт или недоступна, запрос использует primary. Это предотвращает сохранение устаревшей заблокированной карточки в новом поколении cache. Все записи, checkout snapshots и бизнес-проверки используют primary. Проверка `verify_replica.py` действительно останавливает только свою standby и затем восстанавливает её; сохраняет JSON с чтением на standby, запретом UPDATE, Trace-ID HTTP-чтения и fallback.

Возврат к основному профилю без удаления данных:

```sh
docker compose -f docker-compose.yml -f docker-compose.replica.yml stop postgres-replica
docker compose up -d
```

Предупреждение Compose об orphan-контейнерах относится к двум собственным дополнительным сервисам этого профиля. Удалять их или том не требуется. После длительного отключения standby, превышающего сохранённый WAL, понадобится новая base backup в новом томе. Автоматического пересоздания/удаления существующего тома скрипт не делает. Локальная asynchronous standby не подтверждает RPO=0 или три зоны доступности.

Реализация основана на [документации PostgreSQL 17 о streaming replication](https://www.postgresql.org/docs/17/warm-standby.html). Это источник механизма, а доказательства запуска находятся в `artifacts/public/replica-summary.json`.

## Старые partitions: реализованный безопасный экспорт

```sh
# Приватный bind-каталог создаётся внутри workspace:
mkdir -p artifacts/private/archive
docker compose run --rm --no-deps -v ./artifacts/private/archive:/app/archive tests \
  python -m scripts.archive export --domain audit --output /app/archive/audit-run-001
docker compose run --rm --no-deps -v ./artifacts/private/archive:/app/archive tests \
  python -m scripts.archive verify --output /app/archive/audit-run-001
```

Для `--domain order` дополнительно экспортируются связанные `order_items` и `order_status_history`. Чтение выполняется миграционной ролью в READ ONLY REPEATABLE READ; runtime права не расширяются. Выбираются только закрытые месячные partitions, полностью предшествующие границе «начало текущего месяца минус год». JSONL формируется PostgreSQL, поэтому денежные decimal digits не проходят через float. Gzip, число строк, SHA256 и manifest проверяются перед успешным завершением; повтор не перезаписывает существующий архив. Права каталога 0700, файлов 0600. Исходные hot partitions и UUID registry сохраняются. Это copy-only экспорт, не автоматическое удаление/перенос данных из PostgreSQL и не WORM.

Реальный интеграционный тест создаёт явно обозначенную fixture в исторической audit-партиции, экспортирует её, сверяет число строк/manifest, проверяет сохранение источника и отказ при повреждении файла. Отчёт теста не публикует содержимое архивов. Для реальной эксплуатации нужен следующий этап:

1. Планировщик запускает экспорт один раз в месяц и кладёт архив и manifest в S3-compatible bucket с заранее включёнными Versioning и Object Lock COMPLIANCE, default retention 3 года.
2. Отдельная роль загрузки имеет PutObject/GetObject/GetObjectRetention, без удаления версий и изменения retention. Вторая проверка читает конкретный VersionId, сверяет SHA256 и `RetainUntilDate`. Bucket policy запрещает незашифрованную загрузку и отсутствие обязательных retention headers.
3. Восстановление проводится в изолированной БД: registry и orders, затем items/history; для audit — registry и журнал, с точным сравнением UUID, count и checksum. Только успешное восстановление и подтверждённый Object Lock разрешают отдельную процедуру освобождения hot storage. Удаление orders требует сохранить логические ссылки на registry и изменить deferred verification согласованной миграцией; текущий exporter ничего не удаляет.
4. Период хранения аудита отсчитывается от события: выгрузка через год с дополнительными тремя годами хранения допустима как более длительная retention. По окончании retention удаление выполняется отдельной ограниченной ролью по утверждённой политике.

S3 Object Lock, автоматическая выгрузка по расписанию и восстановление из S3 в этой локальной сборке **не запускались и не реализованы**. §7 допускает честно зафиксированный план; ACL PostgreSQL и SHA256 не выдаются за Object Lock. Самодельный S3 mock не используется как доказательство WORM. Референс семантики — [Amazon S3 Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html).

## Production-развёртывание и испытания

Обязательные исходные цели сохранены в ARCHITECTURE.md и REQUIREMENTS.md. Перед production-приёмкой потребуются отдельные серверы/зоны, production secrets и сертификаты, а также:

- PostgreSQL primary и две standby в независимых AZ, synchronous quorum `ANY 2 (az_b, az_c)` и `synchronous_commit=remote_apply`; fencing старого primary перед promotion, witness/consensus и управляемое переключение DSN. При потере quorum CP-записи останавливаются. Один Mac не моделирует независимые AZ.
- Redis Cluster 3 master + 3 replica, Kafka минимум 3 broker с replication factor 3/min ISR 2 и acks=all; реплики Elasticsearch и MongoDB replica set. Для Kafka существующие topics нужно переназначить явно, одного изменения defaults недостаточно.
- TLS/mTLS и отдельные service credentials между узлами; production webhook DNS/IP allowlist; backup и PITR с регулярным восстановлением; независимый WORM bucket для аудита.
- Несколько Gateway и stateless gRPC-процессов за балансировкой, ограниченные SQL pools, HPA по CPU<70% и метрикам очередей, минимальная ёмкость на три AZ по исходному расчёту. Общие Redis/SQL ключи уже обеспечивают межпроцессную идемпотентность; инфраструктурная балансировка и autoscaling локально не развёрнуты.
- Нагрузка 1000 RPS с checkout p95<150ms/p99<300ms, отдельный прогон 5000 RPS и исходный capacity peak 5200 RPS, нагрузка при потере AZ, outage/failover с измерением потерь и RTO<30s. Измерять успешные и ошибочные запросы, CPU, насыщение pools, Kafka lag и ошибки отдельно. Скрипт `tests/load/benchmark.py` даёт локальную воспроизводимую базу; текущие умеренные результаты не экстраполируются.
- SLA≥99.99% оценивается длительным мониторингом доступности; PCI DSS Level 1 требует независимой оценки области сертификации и процедур. Synthetic tokens, AES и TLS являются локальными контролями, не сертификатом.

Ни одна production-цель не помечается «проверено» на основании лишь этого документа.

## Финальная подготовка V2 (12.12.2026)

Главная страница открывает явно подписанную демовитрину: серверный attributes-фильтр `showcase=ryadom` выбирает8товаров. Переключатель «Открыть полный каталог» показывает все активные записи, включая исторические тестовые. Названия не используются для скрытия. Поиск, фильтры, total и пагинация рассчитываются существующим API. Для нового товара продавец может добавить характеристику `showcase=ryadom`, чтобы включить его в демовитрину. Обычные товары доступны в полном каталоге. Повтор seed сохраняет цены, изображения, UUID и остатки.

Магазины demo-продавцов называются «Рядом Техника» и «Дом и свет»; основной товар Quiet принадлежит merchant@demo.local. Все5demo-аккаунтов доступны. У pending@demo.local активна авторизация, но профиль продавца ожидает KYC.

Карточка товара повторно читает серверные рейтинг и отзывы каждые2секунды. Раньше однократный снимок агрегата мог устареть, пока Kafka уже публиковала новый отзыв. Локального вычисления рейтинга нет. Новые тесты ожидают серверные5,00/1 после отзыва и0 после hide.

Новые проверки V2: backend47passed/2skipped/46,62с; Playwright7/7/24,0с; без HTTP mocks. Два crash-теста не запускались. Chrome desktop/mobile проверены; Safari/Firefox не проверялись. Новый единый отчёт подготовлен отдельно от неизменённых оригиналов SRS2_SUBMISSION. GitHub не обновляется.

Актуальная печатная схема клиентского слоя: [SVG](diagrams/frontend-integration.svg), [PNG](figures/frontend-integration.png). Она дополняет сохранённую схему backend и показывает Browser → Gateway → Nginx для статики, Gateway → gRPC-сервисы → их хранилища и внешние mocks. Ни React, ни Nginx не обращаются к БД напрямую.
