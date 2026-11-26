# Соответствие СРС2 исходному СРС1

Источник требований: исходный DOCX и девять PNG; точная трассировка — [REQUIREMENTS](REQUIREMENTS.md). Полный журнал команд/ранних ошибок/исправлений — [PROGRESS](PROGRESS.md). Непройденные сценарии не считаются успешными.

## Функциональная реализация

Реализованы все 15 FR в отдельных сервисах: поиск/фильтры/attributes/pagination; корзина и сохраняемый checkout с резервами; явное mock3DS подтверждение и signed callback; история, раздельные позиции multi-merchant заказа, сборка/отгрузка/доставка; отзывы на свою доставленную позицию. Merchant управляет собственными карточками после KYC, остатками, webhook, CSV/XLSX реестром и выводом доступного баланса. Admin BFF выполняет KYC, блокировку контента/аккаунтов, комиссии, скрытие отзывов, мониторинг и обработку фрода.

35 исходных method/path пар сохранены в OpenAPI Gateway; первый реальный сквозной тест прошёл все35операций. Дополнительные routes перечислены отдельно в DECISIONS. Суммы — Decimal/NUMERIC, JSON строки с двумя знаками; amount/currency нельзя передать в intent. Авторизация не доверяет клиентским merchant_id/user_id/role headers, JWT заблокированного аккаунта отвергается.

Девять доменных сервисов плюс Gateway не объединены в один процесс. Все7БД PostgreSQL и27исходныхтаблиц созданы с типами/nullability/FK/unique/CHECK. Изоляция ролей и append-only права фактически проверены. Redis/Kafka/ES/Mongo реальные, внутренние зависимости — protobuf/gRPC, внешние mock — отдельные HTTP процессы и volumes. Миграции и seed идемпотентны. У исходного PK(id) при monthly RANGE есть явно описанное физическое отличие — registry+PK(id,created_at), не скрытая замена UUID.

## Нефункциональные требования

| Требование СРС1 | Локальные механизмы | Практический предел |
|---|---|---|
| NFR1: checkout p95<150ms,p99<300ms@1000RPS | реальные Saga/SQL/Lua/gRPC, воспроизводимый load script | 1000RPS и целевые percentiles не подтверждены; результаты modest run фиксируются отдельно |
| NFR2: SLA99.99%,5000RPS,CPU<70% | stateless контейнеры, health/restart, deadlines, private networks | нет autoscaling/продолжительного SLA испытания; один Mac |
| NFR3: TTL24h,replay<50ms | encrypted Redis replay, canonical fingerprint, distributed lock, durable SQL key/response, conflict409 | механизмы проверяются интеграционно; <50ms не обещается без измерения |
| NFR4: PCI DSS Level1,AES256GCM,TLS1.3,PAN tokenization | Argon2, JWT/refresh rotation, AES sensitive fields, TLS1.3-only, HMAC, synthetic tokens | реальный PAN не принимается; PCI certification отсутствует |
| NFR5: at-least-once24h,max10до200 | Mongo schedule/lease/history, HMAC, retries503→200, backoff169s по умолчанию | тестовый clock0.025s задан явно override; production defaults не заменены |
| NFR6: RPO0,3AZ sync,RTO<30s | durable volumes/outbox/inbox, Redis replica, recovery | PG primary один, Kafka broker один; multi-AZ/failover/RPO/RTO не доказаны |
| NFR7: Trace-ID,immutable audit3года | сквозной UUID HTTP/gRPC/Kafka, реальные redacted audit события, monthly partitions, ACL запрет UPDATE/DELETE/TRUNCATE | S3 Object Lock/WORM и испытание retention3года не реализованы |

Числа production sizing и противоречия 5000vs5200RPS/CPU70%vs72% сохранены в CAPACITY. Локальный запуск не изображает30productionсерверов.

## Точные отклонения и открытые пункты

- Описание ответов OpenAPI завершено: response/error DTO всех обязательных JSON routes, бинарные MIME CSV/XLSX, callback schemas. Фактические успешные JSON всех35операций проходят Pydantic-проверку в интеграционном fixture. Подписанные некорректные callback возвращают422 после проверки HMAC.
- Задержки create/update поиска и review/hide рейтинга измеряются от начала мутации до видимости через реальный HTTPS; все четыре локальные проверки имеют deadline3s. Значения сохраняются в catalog-visibility.json. Это не latency percentile под production-нагрузкой.
- Catalog hot standby реализована отдельным docker-compose.replica.yml и реально проверена: read routing, replay LSN guard, запрет записи, HTTP trace, stop/start с primary fallback. Основной профиль остаётся на primary; это не3AZ или автоматический production failover.
- Реализован scripts/archive.py: copy-only экспорт старых закрытых partitions, Order items/history, READ ONLY REPEATABLE READ, gzip JSONL/manifest/count/SHA256, запрет перезаписи. Интеграционный test_archive.py проверяет реальную старую fixture, источник и обнаружение повреждения. Автоматическое S3/WORM хранение, hot eviction и восстановление из S3 не реализованы; отдельный план предусмотрен DEPLOYMENT.md, что допускает§7ТЗ.
- Общий Request/Reply protobuf содержит operation+JSON, отдельный service на домен; HTTP DTO строго типизированы Pydantic. Это настоящий gRPC, но отдельные DTO каждого метода в protobuf пока не выделены.
- Вместо слепого Redis INCRBY после компенсации применяется authoritative SQL reconciliation под SKU lock; дополнительная локальная очередь подавляет polling storm. Оба исходных барьера сохранены.
- Inventory подписан на Kafka со своим inbox, подтверждение/освобождение выполняет устойчивый Order-оркестратор по gRPC. Это позволяет атомарно проверять все позиции при поздней оплате.
- Mock 3DS confirmation и delivery helpers проходят через Gateway; управляющие fail/delay/CRM endpoints доступны только внутри Docker с demo key. Внешние mock используют SQLite только для собственной устойчивости; все доменные БД — PostgreSQL.
- Публичный URL репозитория не создан. Локальный Git и инструкции готовы; remote/push без разрешения не выполнялись.
- Итоговый прогон текущей сборки: **45 passed, 2 skipped, 51.08s**; flash-sale 100/50 — 50 HTTP201 / 50 HTTP409. Повторно прошли оба crash-теста (Order RestartCount0→1), Kafka outage/recovery и полное stop/up persistence всех хранилищ; resilience-all.json, 187.68s. Результаты не экстраполируются на production-нагрузку.

Отчёт для владельца — [PDF](review/SRS2_REVIEW.pdf), [DOCX](review/SRS2_REVIEW.docx); 23 настоящих изображения Chrome, команды, manifest и проверка качества. Версия для преподавателя готовится по отдельной команде. Публичный remote не создавался: §0.5 требует отдельного разрешения на публикацию.
