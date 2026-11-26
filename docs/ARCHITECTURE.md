# Реализуемая топология

Источник: HLD СРС1, стр. 10–14. Каждый домен — отдельный gRPC процесс и контейнер. Для публикации outbox и чтения Kafka контейнер запускает второй Python процесс своего домена. Общие библиотеки содержат транспорт/конфигурацию, а SQL и бизнес-логика принадлежат владельцу БД. Gateway и Admin BFF SQL-подключений не имеют.

```mermaid
flowchart TD
  customer[Покупатель Web/Mobile] -->|HTTPS JSON TLS1.3| gateway
  merchant_ui[Кабинет продавца] -->|HTTPS JSON| gateway
  admin_ui[Админ-панель] -->|HTTPS JSON| gateway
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

Протокол protobuf содержит отдельный service для каждого домена и общий Request/Reply с operation и JSON payload. Схемы REST строго проверяет Pydantic (extra=forbid), Decimal не преобразуется в protobuf double. Это минимальный общий контракт реального gRPC/HTTP2; детализацию protobuf по каждому DTO можно развивать без изменения 35 REST путей. Service key передаётся только metadata, пользователь — подписанный JWT; роль из HTTP headers не доверяется.

Kafka topics перечислены в `shared/worker.py`. У каждого подписчика своя consumer group. Producer ждёт broker acknowledgement; outbox помечается только после него. Manual offsets commit следует за локальной транзакцией inbox/side effect. Повтор индексации перезаписывает один документ и пересчитывает агрегат отзывов из truth, поэтому не удваивает рейтинг. Order подтверждает Inventory при обработке payment.succeeded; Inventory также читает Kafka в отдельной группе и хранит inbox, но состояние резерва изменяет RPC оркестратора. Merchant gross/commission первоначально pending; баланс становится доступен только после события оплаченного заказа. Это исключает вывод до компенсации истёкшего резерва.

Notification сначала сохраняет доставку в Mongo с unique event+merchant+subscription, затем подтверждает offset. Scheduler использует lease, хранит попытки/следующее время в Mongo, останавливается только на 200 либо после 10 попыток/24h. Смена подписки отменяет старые незавершённые доставки. URL строго разрешён только для внутренней mock CRM; production allowlist нужно расширять с DNS/IP validation, не отключая защиту.

Концептуальные DBML по семи БД находятся в `docs/erd/`. Фактический физический экспорт делает `scripts/export_schema.py`: включает дополнительные таблицы/registry/constraints. Исходные PNG остаются приватными. Общие логические ссылки приведены в `docs/erd/logical.dbml`.
