# Соответствие СРС2 исходному СРС1

Проверено 27.11.2026 на macOS ARM64. Подробная трассировка — [REQUIREMENTS](REQUIREMENTS.md), результат этапа — [PROGRESS](PROGRESS.md), инженерные отличия и enum — [DECISIONS](DECISIONS.md).

Все **15 функциональных требований**, **35 исходных REST-операций** и **27 исходных SQL-таблиц в семи изолированных БД** реализованы и проверены реальными интеграционными тестами. Сохранены отдельные Gateway и девять сервисов/BFF, настоящий protobuf/gRPC, PostgreSQL, Redis с AOF и репликой, Kafka, Elasticsearch, MongoDB и три внешних mock-сервиса. Dockerfile, Compose, миграции, seed, README и тесты входят в репозиторий. Инструкция демонстрации — `DEMO_GUIDE.md` в корне.

Итоговый pytest: **46 passed, 2 skipped, 46,46 с**. Два skipped — отдельные аварийные сценарии; оба реально прошли с Docker RestartCount 0→1. Все четыре сценария восстановления прошли за **187,13 с**, включая Kafka outage и полное stop/up без удаления томов. Flash-sale: 100 одновременных покупателей, stock=50, ровно 50 HTTP201 и 50 HTTP409, oversell отсутствует. XML/JSON текущей проверки сохраняются в `artifacts/public/`, предыдущие доказательства — во внешнем архиве.

Финальная проверка исправила реальную блокировку подозрительного платежа: challenge отклоняется, резерв освобождается, поздний успех банка возвращается без проводок продавца. Дополнены проверки фильтра рейтинга и альтернативного способа оплаты. Отсутствовавшая C1 возвращена в таблицу нового отчёта; причина была в извлечении строки старого отчёта, а не в отсутствии поиска.

| NFR: исходная цель | Локальная реализация и проверка | Ограничение |
|---|---|---|
| NFR1: p95<150 мс, p99<300 мс при 1000 RPS | Checkout 30,68 RPS, p95 44,02 мс, p99 91,77 мс; 4 клиента, 10 с | 1000 RPS не испытаны |
| NFR2: SLA≥99,99%, 5000 RPS, CPU<70% | Healthchecks, restart, deadlines, stateless процессы | Нет autoscaling и длительного SLA-теста |
| NFR3: TTL 24 ч, replay<50 мс | Redis lock/replay/fingerprint, durable SQL, конфликт409; replay p99 22,41 мс при 35,20 RPS | Измерение относится только к умеренной нагрузке |
| NFR4: PCI DSS Level 1, токенизация, AES-256-GCM, TLS1.3 | Argon2, rotation refresh, ownership, AES, HMAC, TLS1.3-only, synthetic tokens | Реальные PAN/CVV не принимаются; сертификации нет |
| NFR5: at-least-once, 24 ч, max10 до200 | Mongo schedule/lease/history, HMAC, backoff169 с; реальные503→200 и10 неудач | Тестовый clock0,025 с указан явно; сутки реального времени не ожидались |
| NFR6: RPO=0, sync3AZ, RTO<30 с | Реальные crash/restart, outbox/inbox, persistence; отдельная PG hot standby | Один Mac, асинхронная standby; цели3AZ/RPO/RTO не подтверждены |
| NFR7: Trace-ID, immutable audit3 года | HTTP/gRPC/Kafka Trace-ID, append-only ACL и partitions; copy-only архив с SHA256 | Нет S3 Object Lock, автоматического cold eviction/restore и испытания retention |

Все production-цели сохраняются в [ARCHITECTURE](ARCHITECTURE.md) как требования и план внедрения, не как достигнутые результаты. Расчёт 5200 RPS и отдельная цель autoscale5000 RPS сохранены без подмены.

Обоснованные отличия: физический PK `(id,created_at)` и UUID registry в Order/Audit; дополнительные локальные outbox/inbox, Saga и idempotency таблицы; общий Request/Reply protobuf с JSON и отдельными service; дополнительные challenge/dispatch/delivery/KYC routes. Логические UUID-ссылки между БД не превращены в cross-DB FK. Полная физическая модель — `docs/erd/*-physical.dbml`, исходные поля — `docs/schema.json`; девять визуальных схем — `docs/diagrams/`.

Финальные DOCX/PDF размещены рядом с workspace в `../SRS2_SUBMISSION/`; первая страница оставлена под титул. Исходный код опубликован: [https://github.com/notlowry/srs2-marketplace](https://github.com/notlowry/srs2-marketplace). Репозиторий публичный, доступность без авторизации проверена. Приватные исходники, env, ключи, токены и устаревшие отчёты не входят в публикуемую историю. Для сдачи пользователь заполняет только зарезервированный титульный лист.
