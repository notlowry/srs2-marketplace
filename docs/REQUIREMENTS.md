# Матрица соответствия СРС1 → СРС2

Статус «проверено» означает фактический запуск указанной проверки. Численные NFR сохраняются как цели до измерений.

Контрольная точка 2026-11-26: обязательная локальная реализация завершена. Итоговый прогон **45 passed, 2 skipped, 51.08s** (integration-review.xml). Все 35 API, структуры успешных ответов, MIME экспорта и 27 исходных таблиц проверены. Flash-sale 100/50: 50 HTTP201 / 50 HTTP409 без oversell. Четыре реальных аварийных сценария текущей сборки прошли за 187.68s. Catalog create/update/review/hide: 0.115–0.196s при цели ≤3s. Необязательная PostgreSQL standby и copy-only экспорт старых partitions реально проверены. Численные production NFR сохраняют статус «частично»; разрешённые §7 локальные границы описаны в [DEPLOYMENT](DEPLOYMENT.md).

## Функциональные требования

| ID | Требование | Источник | Реализация | Проверка | Статус |
|---|---|---|---|---|---|
| C1 | Поиск и фильтры | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/catalog/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations; test_catalog_cached_empty_search_refreshes_after_index_commit | проверено |
| C2 | Корзина | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/order/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations | проверено |
| C3 | Checkout и резервы | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/order/ | tests/integration/test_api.py::test_05_flash_sale_100_concurrent_real_checkouts; test_saga_crash.py | проверено |
| C4 | Оплата и 3DS | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/payment/ | tests/integration/test_api.py::test_04_idempotency_concurrent_durable_and_payment_locks; test_06_expiry_late_payment_refund_and_redis_rebuild | проверено |
| C5 | История и статусы | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/order/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations | проверено |
| C6 | Отзывы после доставки | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/catalog/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations; test_03_security_input_and_ownership | проверено |
| M1 | Карточки своих товаров после KYC | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/catalog/ | tests/integration/test_failures.py::test_blocked_archived_checkout_and_cache_invalidation | проверено |
| M2 | Остатки SKU | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/inventory/ | tests/integration/test_api.py::test_05_flash_sale_100_concurrent_real_checkouts; test_06_expiry_late_payment_refund_and_redis_rebuild | проверено |
| M3 | Уведомления, сборка, логистика | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/order/ | tests/integration/test_failures.py::test_webhook_retry_and_max_attempts_persisted_mongo; test_api.py::test_02_complete_workflow_all_35_operations | проверено |
| M4 | Реестр и CSV/XLSX | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/payment/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations | проверено |
| M5 | Баланс и вывод | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/payment/ | tests/integration/test_failures.py::test_payout_concurrency_and_failed_reversal | проверено |
| A1 | KYC | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/merchant/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations | проверено |
| A2 | Модерация | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/catalog/ | tests/integration/test_failures.py::test_blocked_archived_checkout_and_cache_invalidation; test_api.py::test_02_complete_workflow_all_35_operations | проверено |
| A3 | Комиссии | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/catalog/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations | проверено |
| A4 | Фрод и блокировки | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/admin_bff/ | tests/integration/test_api.py::test_02_complete_workflow_all_35_operations; test_03_security_input_and_ownership | проверено |

## Нефункциональные требования

| ID | Требование | Источник | Реализация | Проверка | Статус |
|---|---|---|---|---|---|
| NFR1 | checkout p95 <150 ms, p99 <300 ms, 1000 RPS | СРС1 этап 2, стр. 4–6; ТЗ §7 | shared/; services/; docker-compose.yml | tests/load/benchmark.py; checkout30.68RPS, p95=44.02ms, p99=91.77ms | частично |
| NFR2 | SLA ≥99.99%, autoscale 5000 RPS, CPU <70% | СРС1 этап 2, стр. 4–6; ТЗ §7 | shared/; services/; docker-compose.yml | Compose healthchecks/restart; SLA/autoscale не испытаны | частично |
| NFR3 | Idempotency TTL 24h, replay <50 ms | СРС1 этап 2, стр. 4–6; ТЗ §7 | shared/; services/; docker-compose.yml | test_api.py::test_04_idempotency_concurrent_durable_and_payment_locks; load-replay.json: p99=22.41ms при35.20RPS | частично |
| NFR4 | PCI DSS Level 1, PAN tokenization, AES-256-GCM, TLS1.3 | СРС1 этап 2, стр. 4–6; ТЗ §7 | shared/; services/; docker-compose.yml | test_failures.py::test_tls13_only; tests/unit/test_security.py; PCI certification отсутствует | частично |
| NFR5 | Webhook at-least-once, backoff 24h, max 10 до 200 | СРС1 этап 2, стр. 4–6; ТЗ §7 | shared/; services/; docker-compose.yml | test_failures.py::test_webhook_retry_and_max_attempts_persisted_mongo; явный ускоренный clock0.025s | частично |
| NFR6 | RPO=0, 3 AZ synchronous replication, RTO <30s | СРС1 этап 2, стр. 4–6; ТЗ §7 | shared/; services/; docker-compose.yml | scripts/verify_resilience.py; local restart/stop-up; 3AZ отсутствуют | частично |
| NFR7 | Trace-ID, immutable audit 3 года | СРС1 этап 2, стр. 4–6; ТЗ §7 | shared/; services/; docker-compose.yml | test_api.py::test_07_audit_trace_and_outbox_replay; test_schema.py::test_audit_child_partitions_append_only; WORM отсутствует | частично |

## Исходный API — 35 операций

| № | Method/path | Источник | Реализация | Проверка | Статус |
|---|---|---|---|---|---|
| API01 | POST /v1/auth/register | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API02 | POST /v1/auth/login | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API03 | POST /v1/auth/refresh | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API04 | GET /v1/products | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API05 | GET /v1/products/{id} | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API06 | POST /v1/products | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API07 | PATCH /v1/products/{id} | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API08 | POST /v1/reviews | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API09 | GET /v1/cart | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API10 | POST /v1/users/me/addresses | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API11 | GET /v1/users/me/addresses | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API12 | POST /v1/cart/items | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API13 | PATCH /v1/cart/items/{id} | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API14 | DELETE /v1/cart/items/{id} | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API15 | POST /v1/orders | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API16 | GET /v1/orders | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API17 | GET /v1/orders/{id} | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API18 | POST /v1/payments/intents | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API19 | POST /v1/payments/webhook | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API20 | PUT /v1/merchant/inventory/{product_id} | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API21 | POST /v1/merchant/orders/{id}/confirm | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API22 | GET /v1/merchant/transactions | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API23 | POST /v1/merchant/payouts | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API24 | GET /v1/merchant/transactions/export | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API25 | POST /v1/merchant/documents | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API26 | GET /v1/merchant/orders | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API27 | PUT /v1/merchant/webhook | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API28 | POST /v1/admin/merchants/{id}/approve | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API29 | PATCH /v1/admin/products/{id}/block | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API30 | PATCH /v1/admin/categories/{id}/commission | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API31 | PATCH /v1/admin/users/{id}/block | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API32 | GET /v1/admin/fraud-alerts | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API33 | PATCH /v1/admin/fraud-alerts/{id} | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API34 | PATCH /v1/admin/reviews/{id}/hide | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |
| API35 | GET /v1/admin/merchants | СРС1 стр. 24–25, ТЗ §4 | services/gateway/ | tests/integration/test_api.py | проверено |

## Исходные таблицы — 27

| БД.таблица | Источник | Реализация | Проверка | Статус |
|---|---|---|---|---|
| auth_db.users | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/auth/001_initial.sql | tests/integration/test_schema.py | проверено |
| auth_db.user_addresses | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/auth/001_initial.sql | tests/integration/test_schema.py | проверено |
| auth_db.refresh_tokens | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/auth/001_initial.sql | tests/integration/test_schema.py | проверено |
| merchant_db.merchants | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/merchant/001_initial.sql | tests/integration/test_schema.py | проверено |
| merchant_db.merchant_documents | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/merchant/001_initial.sql | tests/integration/test_schema.py | проверено |
| merchant_db.merchant_webhooks | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/merchant/001_initial.sql | tests/integration/test_schema.py | проверено |
| catalog_db.categories | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/catalog/001_initial.sql | tests/integration/test_schema.py | проверено |
| catalog_db.products | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/catalog/001_initial.sql | tests/integration/test_schema.py | проверено |
| catalog_db.product_images | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/catalog/001_initial.sql | tests/integration/test_schema.py | проверено |
| catalog_db.product_attributes | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/catalog/001_initial.sql | tests/integration/test_schema.py | проверено |
| catalog_db.reviews | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/catalog/001_initial.sql | tests/integration/test_schema.py | проверено |
| inventory_db.inventory | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/inventory/001_initial.sql | tests/integration/test_schema.py | проверено |
| inventory_db.inventory_reservations | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/inventory/001_initial.sql | tests/integration/test_schema.py | проверено |
| inventory_db.outbox_events | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/inventory/001_initial.sql | tests/integration/test_schema.py | проверено |
| order_db.carts | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/order/001_initial.sql | tests/integration/test_schema.py | проверено |
| order_db.cart_items | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/order/001_initial.sql | tests/integration/test_schema.py | проверено |
| order_db.orders | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/order/001_initial.sql | tests/integration/test_schema.py | проверено |
| order_db.order_items | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/order/001_initial.sql | tests/integration/test_schema.py | проверено |
| order_db.order_status_history | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/order/001_initial.sql | tests/integration/test_schema.py | проверено |
| order_db.outbox_events | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/order/001_initial.sql | tests/integration/test_schema.py | проверено |
| order_db.processed_events | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/order/001_initial.sql | tests/integration/test_schema.py | проверено |
| payment_db.payments | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/payment/001_initial.sql | tests/integration/test_schema.py | проверено |
| payment_db.merchant_transactions | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/payment/001_initial.sql | tests/integration/test_schema.py | проверено |
| payment_db.payouts | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/payment/001_initial.sql | tests/integration/test_schema.py | проверено |
| payment_db.fraud_alerts | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/payment/001_initial.sql | tests/integration/test_schema.py | проверено |
| payment_db.outbox_events | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/payment/001_initial.sql | tests/integration/test_schema.py | проверено |
| audit_db.audit_logs | СРС1 ERD стр. 16–21, ТЗ §3 | migrations/audit/001_initial.sql | tests/integration/test_schema.py | проверено |

## Девять диаграмм

| Диаграмма | Источник | Воспроизводимая реализация | Проверка | Статус |
|---|---|---|---|---|
| hld | .srs1/diagrams/hld.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| logical-erd | .srs1/diagrams/logical-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| auth-erd | .srs1/diagrams/auth-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| merchant-erd | .srs1/diagrams/merchant-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| catalog-erd | .srs1/diagrams/catalog-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| inventory-erd | .srs1/diagrams/inventory-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| order-erd | .srs1/diagrams/order-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| payment-erd | .srs1/diagrams/payment-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |
| audit-erd | .srs1/diagrams/audit-erd.png; DOCX стр. 10–21 | docs/ARCHITECTURE.md / docs/erd/ | исходник сверен; test_schema выполнен; physical DBML в docs/erd | проверено |

## Архитектурные компоненты

| Компонент | Источник | Реализация | Проверка | Статус |
|---|---|---|---|---|
| gateway | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| auth | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| merchant | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| catalog | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| order | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| inventory | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| payment | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| notification | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| audit | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| admin-bff | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| mock-bank | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| mock-merchant-crm | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| mock-logistics | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| PostgreSQL 7 DB / роли | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| Redis AOF / Lua | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| Kafka outbox / inbox | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| Elasticsearch | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| MongoDB | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| gRPC / protobuf / deadlines | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| TLS1.3 / JWT / API key | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| Saga recovery | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| месячные partitions | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |
| миграции / seed / Docker ARM64 | HLD стр. 10–14; ТЗ §2,5–8 | docker-compose.yml; services/; shared/ | tests/integration/ | проверено |

## Дополнения

Точные дополнительные таблицы, поля и маршруты перечислены в docs/DECISIONS.md. Production требования кластера/архивирования учитываются отдельно от локальных результатов.

Дополнительные проверки: scripts/verify_resilience.py (Order ACK/Saga crash с Docker restart, Kafka outage, stop/up persistence) и scripts/export_schema.py (фактические PK/FK/indexes/partition keys). Все четыре сценария runner прошли; физические DBML сохранены в docs/erd. Точные команды и свидетельства — в PROGRESS.

## Проверка комплекта отчёта26.11.2026

Для владельца подготовлен отчёт в docs/review/. Актуальный pytest: 45 passed, 2 skipped, 51.08s. Response/error schemas, callback bodies и MIME присутствуют. Реальные JSON проверяются в Api.request. Измерения каталога — catalog-visibility.json; hot standby/routing/outage — replica-summary.json; integrity архива — archive-summary.json. Производственная сертификация, 3AZ, целевая нагрузка и S3 WORM не выдаются за пройденные локальные испытания.

| Дополнительный пункт | Источник | Реализация | Реальная проверка | Статус |
|---|---|---|---|---|
| Схемы ответа/error/MIME | ТЗ §4 | services/gateway/responses.py; shared/callbacks.py | test_01_openapi_exact_operations; реальные JSON через Api.request | проверено |
| Catalog visibility ≤3s | ТЗ §6 | services/catalog/domain.py; shared/worker.py | catalog-visibility.json, create/update/review/hide | проверено |
| Catalog hot standby/routing | ТЗ §6–7, необязательный профиль | docker-compose.replica.yml; shared/db.py | scripts/verify_replica.py, реальный stop/start | проверено |
| Экспорт partitions старше года | ТЗ §7, разрешённая локальная граница | scripts/archive.py; docs/DEPLOYMENT.md | test_archive.py; источник сохранён, повреждение отвергнуто | проверено |
| S3 Object Lock, eviction и restore | ТЗ §7, production objective | docs/DEPLOYMENT.md, точный план | NOT RUN, локальный S3 не развёрнут | частично |
