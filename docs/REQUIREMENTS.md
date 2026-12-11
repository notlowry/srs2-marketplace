# Матрица соответствия СРС1 → СРС2

Статус «проверено» означает фактический запуск указанной проверки. Численные NFR сохраняются как цели до измерений.

Контрольная точка27.11.2026: **46 passed,2 skipped,46,46 с** (`integration-clean.xml`). Отдельно прошли оба fault-теста и все4сценария восстановления за187,13 с. Все35API и27таблиц проверены. Flash100/50:50HTTP201/50HTTP409. Фильтр рейтинга, альтернативная оплата и фактическая блокировка intent подтверждены регрессионными тестами. Production NFR сохраняют статус «частично»; границы и план — [ARCHITECTURE](ARCHITECTURE.md).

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
| A4 | Фрод и блокировки | СРС1 этап 1, стр. 2–4; ТЗ §1 | services/admin_bff/; services/payment/ | tests/integration/test_admin_block.py; test_api.py::test_03_security_input_and_ownership | проверено |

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
| hld | .srs1/diagrams/hld.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| logical-erd | .srs1/diagrams/logical-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| auth-erd | .srs1/diagrams/auth-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| merchant-erd | .srs1/diagrams/merchant-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| catalog-erd | .srs1/diagrams/catalog-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| inventory-erd | .srs1/diagrams/inventory-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| order-erd | .srs1/diagrams/order-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| payment-erd | .srs1/diagrams/payment-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |
| audit-erd | .srs1/diagrams/audit-erd.png; DOCX стр. 10–21 | docs/diagrams/; docs/erd/ | исходник сверен; test_schema; SVG/PNG визуально проверены | проверено |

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

## Финальная проверка27.11.2026

Академический отчёт и PDF подготовлены отдельно от прежнего SRS2_REVIEW. Последний сохранён во внешнем архиве. Итоговый pytest46passed/2skipped за46,46с; отдельные fault runs и Kafka/persistence прошли. Матрица включает C1; рейтинг и альтернативная оплата проверены явно. Реальная блокировка pending intent проверена в test_admin_block.py. Каталог после очистки:0,1266–0,1708с при deadline3с. Production NFR остаются целями.

| Дополнительный пункт | Источник | Реализация | Реальная проверка | Статус |
|---|---|---|---|---|
| Схемы ответа/error/MIME | ТЗ §4 | services/gateway/responses.py; shared/callbacks.py | test_01_openapi_exact_operations; реальные JSON через Api.request | проверено |
| Catalog visibility ≤3s | ТЗ §6 | services/catalog/domain.py; shared/worker.py | catalog-visibility.json, create/update/review/hide | проверено |
| Catalog hot standby/routing | ТЗ §6–7, необязательный профиль | docker-compose.replica.yml; shared/db.py | scripts/verify_replica.py, реальный stop/start | проверено |
| Экспорт partitions старше года | ТЗ §7, разрешённая локальная граница | scripts/archive.py; docs/ARCHITECTURE.md | test_archive.py; источник сохранён, повреждение отвергнуто | проверено |
| S3 Object Lock, eviction и restore | ТЗ §7, production objective | docs/ARCHITECTURE.md, точный план | NOT RUN, локальный S3 не развёрнут | частично |
| Публикация кода и ссылка | Финальное задание §7 | https://github.com/notlowry/srs2-marketplace | Публичная страница, README и API без авторизации | проверено |

## Расширение: frontend (задание 12.12.2026)

| Требование | Реализация | Проверка | Статус |
|---|---|---|---|
| Каталог/поиск/фильтры/товар/отзывы/наличие | frontend/src/catalog.tsx | Playwright + реальные API | Проверено |
| Регистрация/вход/refresh/выход/RBAC | frontend/src/api.ts, frontend/src/auth.tsx | Playwright, API ownership | Проверено |
| Корзина/адреса/checkout/idempotency/3DS/заказы/отзыв | frontend/src/customer.tsx | Сквозная покупка через браузер | Проверено |
| Товары/остатки/сборка/логистика/финансы/экспорт/вывод/KYC/webhook | frontend/src/seller.tsx | Playwright с отдельными сущностями | Проверено |
| KYC/товары/отзывы/комиссии/пользователи/fraud | frontend/src/admin.tsx | Playwright с отдельными сущностями | Проверено |
| Единый HTTPS origin/Swagger/ARM64/Compose | frontend/Dockerfile, Nginx, Gateway | Реальный build/up/health | Проверено |
| Адаптивность/ошибки/отсутствие console errors | frontend/src/styles.css | Chrome 1440×900 и 390×844 | Проверено |
| Сохранность backend/отчёта/данных, без push | Отдельная ветка, дополнение отчёта | Pytest, SHA256, git diff | Проверено |

Доказательства 12.12.2026: Playwright7/7 за23,7с (`artifacts/public/frontend/playwright-final.xml`), backend47passed/2skipped за46,63с (`backend.xml`), `tests/integration/test_frontend_reads.py` — все10новых GET, ownership и401/403/404. Регистрация/3DS/доставка/финансы/экспорт/выплата/KYC/модерация/fraud — реальные браузерные операции, не ответы-заглушки. Stock shortage/failed/alternative и double-click/refresh также проверены. Повтор seed сохранил8ID/цен/остатков; исходные184товара/995заказов/1338пользователей сохранены.

Границы: серверного logout, редактирования/удаления адресов и полной истории заказов merchant исходный API не предоставляет; UI честно использует имеющиеся операции. Не запускались заново opt-in fault tests с перезапуском и production load/SLA/3AZ/PCI/WORM; их прежние результаты и ограничения не изменяются. Браузерные сценарии проверены в установленном Chrome158; Safari/Firefox и отдельные сети с обрывами не проверены. Тесты backend покрывают фильтры дат и API fraud resolve; отдельные UI-клики по каждой комбинации дат/статусов и варианту resolved не заявляются проверенными.

## Финальная подготовка V2 (12.12.2026)

Главная страница открывает явно подписанную демовитрину: серверный attributes-фильтр `showcase=ryadom` выбирает8товаров. Переключатель «Открыть полный каталог» показывает все активные записи, включая исторические тестовые. Названия не используются для скрытия. Поиск, фильтры, total и пагинация рассчитываются существующим API. Для нового товара продавец может добавить характеристику `showcase=ryadom`, чтобы включить его в демовитрину. Обычные товары доступны в полном каталоге. Повтор seed сохраняет цены, изображения, UUID и остатки.

Магазины demo-продавцов называются «Рядом Техника» и «Дом и свет»; основной товар Quiet принадлежит merchant@demo.local. Все5demo-аккаунтов доступны. У pending@demo.local активна авторизация, но профиль продавца ожидает KYC.

Карточка товара повторно читает серверные рейтинг и отзывы каждые2секунды. Раньше однократный снимок агрегата мог устареть, пока Kafka уже публиковала новый отзыв. Локального вычисления рейтинга нет. Новые тесты ожидают серверные5,00/1 после отзыва и0 после hide.

Новые проверки V2: backend47passed/2skipped/46,62с; Playwright7/7/24,0с; без HTTP mocks. Два crash-теста не запускались. Chrome desktop/mobile проверены; Safari/Firefox не проверялись. Новый единый отчёт подготовлен отдельно от неизменённых оригиналов SRS2_SUBMISSION. GitHub не обновляется.
