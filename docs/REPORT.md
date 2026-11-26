# Рабочий отчёт СРС2 для сверки владельцем

[PDF](review/SRS2_REVIEW.pdf) · [DOCX](review/SRS2_REVIEW.docx) · [HTML](review/SRS2_REVIEW.html)

Итоговый комплект: 39 страниц PDF, 23 настоящих изображения, 12 таблиц. Тесты: **45 passed, 2 skipped, 51.08s**; оба fault tests прошли отдельно. Полный локальный checklist — [LOCAL_ACCEPTANCE](LOCAL_ACCEPTANCE.md). Отчёт для преподавателя готовится по отдельной команде.

Основание: CODEX_TASK.md и исходный СРС1. Версия содержит реальные снимки Swagger, снимки страниц с фактическим выводом команд и схемы, построенные по PostgreSQL. Персональные данные титульного листа, приватные исходные PNG и секреты не включены.

Статус: обязательная локальная реализация завершена и проверена; прежние пробелы в response schemas и измерении задержки каталога закрыты. Добавлены проверенная PostgreSQL hot standby и экспорт старых partitions. Production-цели и разрешённые§7 границы локального стенда перечислены в разделе 12. Публичный URL репозитория не создавался: публикация требует отдельного разрешения владельца. Это отчёт для личной сверки; версия для преподавателя по текущему запросу не готовится.

## Содержание

1. Основание и результат сверки регламента

2. Цель и функциональные требования

3. Архитектура и технологии

4. Базы данных, ERD и миграции

5. Спецификация API и Swagger

6. Реализация бизнес-процессов

7. Безопасность и надёжность

8. Интеграционные и аварийные проверки

9. Производительность и NFR

10. Запуск и воспроизведение

11. Исправленные ошибки

12. Сверка завершённости и границы локального стенда

Приложение А. Фактические ERD

Приложение Б. Реестр тестов и доказательств

## 1. Основание и результат сверки регламента

Регламентом для этой проверки принят CODEX_TASK.md; это подтверждено владельцем проекта. Требования к содержанию сверены прежде всего с§0, §8 и§9. Архитектура, данные, API и численные цели сопоставлены с§1–7 и источником СРС1. AGENTS.md задаёт границы workspace, приватность исходников и обязанность фиксировать реальные результаты.

Файл CODEX_TASK.md не устанавливает конкретный шрифт, объём или шаблон титульного листа. Для рабочей версии выбраны A4, Times New Roman14 pt, нумерованные разделы, таблицы и подписи «Рисунок N – …». Это принятое оформление, а не приписанное преподавателю правило. DOCX можно редактировать; PDF сохраняет расположение рисунков.

| Пункт | Требование | Факт и статус |
| --- | --- | --- |
| §0.2; §8 | Рабочий backend по СРС1 | Реализован; проверены 15FR и 35 обязательных API. |
| §2 | Раздельные микросервисы и реальные хранилища | 13 прикладных/mock-процессов, 7PostgreSQL БД, Redis+реплика, Kafka, ES, Mongo. |
| §3 | Исходные 27 таблиц, типы, связи, ограничения | Схема проверена на работающем PostgreSQL; физическое отличие PK партиций описано. |
| §4 | 35 операций, Swagger, схемы | Все method/path присутствуют и вызваны. Строгие request DTO, типизированные response/error schemas, MIME CSV/XLSX; фактические JSON проверены по DTO. |
| §8–9 | Dockerfile, Compose, readiness, миграции, seed | Файлы созданы; реальные build/up/config/health/migrate/seed проверены. |
| §8 | Внешние mock-системы | Банк с явным 3DS, CRM с отказами, логистика и payout; отдельные процессы/тома. |
| §8–9 | Реальные интеграционные/аварийные тесты | 45 passed, 2 skipped, 51.08 s; оба fault tests прошли отдельно; stop/up и Kafka outage прошли. |
| §8 | README и примеры запуска/API | README.md содержит setup, демо-аккаунты, curl, Swagger, тесты, диагностику, stop/up. |
| §8 | Отчёт и снимки результатов | Этот DOCX/PDF; реальные изображения встроены, источники и команды указаны. |
| §0.2; §8 | Ссылка на репозиторий | Не закрыто: Git локальный, remote отсутствует. Публикация не выполнялась. |
| §0.3; §8 | Матрица, соответствие и решения | docs/REQUIREMENTS.md, COMPLIANCE.md, DECISIONS.md, PROGRESS.md. |
| §7 | Численные и production NFR | Частично: локальные механизмы проверены, production-кластер и цели не подтверждены. |

## 2. Цель и функциональные требования

Результат работы — локально запускаемый backend маркетплейса для покупателя, продавца и администратора. Покупатель находит товар, оформляет заказ и подтверждает 3DS; продавец проходит KYC, меняет ассортимент и остатки, собирает заказ и получает финансовые проводки; администратор выполняет модерацию и блокировки. Пользовательский интерфейс в задании необязателен; взаимодействие доступно через HTTPS REST и Swagger.

| ID | Требование | Локальная проверка |
| --- | --- | --- |
| C2 | Корзина | Проверено |
| C3 | Checkout и резервы | Проверено |
| C4 | Оплата и 3DS | Проверено |
| C5 | История и статусы | Проверено |
| C6 | Отзывы после доставки | Проверено |
| M1 | Карточки своих товаров после KYC | Проверено |
| M2 | Остатки SKU | Проверено |
| M3 | Уведомления, сборка, логистика | Проверено |
| M4 | Реестр и CSV/XLSX | Проверено |
| M5 | Баланс и вывод | Проверено |
| A1 | KYC | Проверено |
| A2 | Модерация | Проверено |
| A3 | Комиссии | Проверено |
| A4 | Фрод и блокировки | Проверено |

Проверка включает положительные сценарии и проверки роли/собственника. Все 15FR имеют трассировку к сервисам и тестам в REQUIREMENTS.md. Наличие теста не является доказательством отсутствия любых возможных дефектов; в отчёте фиксируется конкретный проверенный набор.

## 3. Архитектура и технологии

Клиенты обращаются к одному HTTPS Gateway. Gateway переводит REST-запросы в настоящие protobuf/gRPC вызовы. Каждый домен работает отдельным процессом и владеет своим хранилищем. Общий Dockerfile и библиотеки транспорта не объединяют домены в один процесс. Notification и Audit обрабатывают Kafka события; Admin BFF собственной БД не имеет.

| Сервис | Ответственность | Хранилище |
| --- | --- | --- |
| gateway | HTTPS, TLS 1.3, JWT, лимиты, идемпотентность, Swagger | Redis; SQL нет |
| auth | Регистрация, вход, refresh, адреса, блокировка | auth_db |
| merchant | Профиль, KYC, webhook-подписки | merchant_db |
| catalog | Карточки, фильтры, модерация, отзывы | catalog_db, Elasticsearch, Redis |
| order | Корзина, Saga, история, логистика | order_db |
| inventory | Остатки, Lua, резервы, expiry | inventory_db, Redis |
| payment | Intent, callback, ledger, refund, payout, фрод | payment_db |
| notification | HMAC webhook, retries, история | MongoDB |
| audit | Trace-ID, неизменяемый журнал | audit_db |
| admin-bff | Административные вызовы владельцам доменов | SQL нет |
| mock-bank | Внешний банк, 3DS, refund, payout | Собственный SQLite volume |
| mock-merchant-crm | Получатель webhook с заданными отказами | Собственный SQLite volume |
| mock-logistics | Отгрузка и подписанная доставка | Собственный SQLite volume |

Один локальный сервер PostgreSQL с семью DATABASE разрешён исходным заданием. Для каждой БД созданы отдельные runtime и migrator роли; PUBLIC CONNECT отозван. Межсервисные связи передаются UUID, физических FK между БД нет. SQLite используется только во внешних mock-сервисах, а не вместо доменных PostgreSQL.

Версии закреплены: Python 3.12.12; PostgreSQL 17.6; Redis 7.4.5; Apache Kafka 3.9.1; Elasticsearch 8.17.10; MongoDB 8.0.13. У образов закреплены manifest digests, зависимости Python — в requirements.lock.txt. Проверенная среда: Docker Engine 28.3.3/Compose 2.39.2, ARM64, 8 CPU и 7, 65 GiB RAM в Docker VM на macOS Apple Silicon.

Полная схема вызовов приведена Mermaid-кодом в ARCHITECTURE.md. Дополнительные проверки к исходному HLD описаны отдельно: Auth→Merchant при регистрации; Catalog/Inventory→Merchant при KYC; Catalog→Order для доставленной позиции; Payment→Order для серверной суммы; Order→Payment для возврата. Направления обратны на уровне сервисов, но конкретные цепочки RPC не вызывают себя рекурсивно. Deadline gRPC8 s; таймаут банка 2 s.

[Рисунок 1 – Фактическая готовность Compose, ресурсы и ответ HTTPS. Снимок Chrome страницы с реальным выводом команд; это не изображение окна Terminal.](review/assets/03-compose.png)

## 4. Базы данных, ERD и миграции

| БД | Исходных таблиц | Имена |
| --- | --- | --- |
| auth_db | 3 | users, user_addresses, refresh_tokens |
| merchant_db | 3 | merchants, merchant_documents, merchant_webhooks |
| catalog_db | 5 | categories, products, product_images, product_attributes, reviews |
| inventory_db | 3 | inventory, inventory_reservations, outbox_events |
| order_db | 7 | carts, cart_items, orders, order_items, order_status_history, outbox_events, processed_events |
| payment_db | 5 | payments, merchant_transactions, payouts, fraud_alerts, outbox_events |
| audit_db | 1 | audit_logs |

Итого 27 исходныхтаблиц. Проверены имена колонок, типы, длины varchar, точность/масштаб NUMERIC, nullability, unique, локальные FK, именованные CHECK и частичный unique index успешного платежа. Дополнительные таблицы outbox/inbox, устойчивых запросов, Saga, registry и shipments перечислены в DECISIONS.md; они не заменяют исходные.

Применены версионированные SQL-миграции с checksum и отдельными ролями миграции. Такой вариант прямо допускается§2 вместо SQLAlchemy/Alembic. Повторный запуск не сбрасывает данные; seed идемпотентно создаёт синтетические учётные записи и товары через владельцев доменов.

PostgreSQL не допускает глобальный PK(id) на RANGE(created_at). Для orders и audit_logs используется физический PK(id, created_at), а глобальную UUID-идентичность защищает registry. Составной FK связывает UUID со временем; отложенный constraint trigger запрещает registry без строки. order_items и order_status_history ссылаются на order_registry. Исходные колонки сохранены; отличие от концептуального ERD явно обозначено.

Месячные партиции создаются миграцией и maintenance-процессом. EXPLAIN подтверждает pruning; runtime Audit не может выполнять UPDATE, DELETE, TRUNCATE ни через родительскую таблицу, ни напрямую через дочерние партиции. scripts/archive.py экспортирует закрытые месячные partitions старше года в приватные gzip JSONL с manifest/count/SHA256; Order включает items/history. Источник не удаляется. Проверены экспорт реальной исторической fixture и отказ при повреждении файла. Автоматическое S3/WORM хранение не развёрнуто; точный план и ограничения приведены в DEPLOYMENT.md.

[Рисунок 2 – Семь настоящих PostgreSQL БД и доступ каждой runtime-роли только к своей доменной БД.](review/assets/04-databases.png)

Фактические ERD показаны в приложении А. Полный экспорт PK/FK, CHECK, индексов и partition keys — docs/erd/*-physical.dbml и schema-actual.json. Исходные приватные диаграммы не копируются в отчёт. Число исходных колонок и связей проверяется относительно точной транскрипции СРС1.

## 5. Спецификация API и Swagger

В работающем OpenAPI проверены все 35 обязательных пар method/path; отсутствующих 0. Положительный сквозной тест вызывает каждую операцию и сохраняет покрытие. Добавочные маршруты 3DS, доставки и чтения KYC описаны отдельно и не учитываются вместо обязательных.

| № | Method/path |
| --- | --- |
| 1 | POST /v1/auth/register |
| 2 | POST /v1/auth/login |
| 3 | POST /v1/auth/refresh |
| 4 | GET /v1/products |
| 5 | GET /v1/products/{id} |
| 6 | POST /v1/products |
| 7 | PATCH /v1/products/{id} |
| 8 | POST /v1/reviews |
| 9 | GET /v1/cart |
| 10 | POST /v1/users/me/addresses |
| 11 | GET /v1/users/me/addresses |
| 12 | POST /v1/cart/items |
| 13 | PATCH /v1/cart/items/{id} |
| 14 | DELETE /v1/cart/items/{id} |
| 15 | POST /v1/orders |
| 16 | GET /v1/orders |
| 17 | GET /v1/orders/{id} |
| 18 | POST /v1/payments/intents |
| 19 | POST /v1/payments/webhook |
| 20 | PUT /v1/merchant/inventory/{product_id} |
| 21 | POST /v1/merchant/orders/{id}/confirm |
| 22 | GET /v1/merchant/transactions |
| 23 | POST /v1/merchant/payouts |
| 24 | GET /v1/merchant/transactions/export |
| 25 | POST /v1/merchant/documents |
| 26 | GET /v1/merchant/orders |
| 27 | PUT /v1/merchant/webhook |
| 28 | POST /v1/admin/merchants/{id}/approve |
| 29 | PATCH /v1/admin/products/{id}/block |
| 30 | PATCH /v1/admin/categories/{id}/commission |
| 31 | PATCH /v1/admin/users/{id}/block |
| 32 | GET /v1/admin/fraud-alerts |
| 33 | PATCH /v1/admin/fraud-alerts/{id} |
| 34 | PATCH /v1/admin/reviews/{id}/hide |
| 35 | GET /v1/admin/merchants |

Два исходных тела сохранены строго: POST /v1/orders принимает delivery_method и address_id, а POST /v1/payments/intents — только order_id. Клиент не задаёт сумму, валюту, владельца или состав checkout. Требуется Idempotency-Key; дополнительные поля отвергаются. Деньги в JSON передаются строками с двумя знаками.

```text
POST /v1/orders
Idempotency-Key: <уникальный ключ>
{"delivery_method":"courier","address_id":"<собственный UUID>"}

POST /v1/payments/intents
Idempotency-Key: <уникальный ключ>
{"order_id":"<UUID заказа>"}
```

[Рисунок 3 – Настоящий Swagger UI работающего HTTPS Gateway, снятый headless Chrome.](review/assets/01-swagger-overview.png)

[Рисунок 4 – Реальная документация checkout: Idempotency-Key, два поля тела и HTTP201.](review/assets/02-swagger-checkout.png)

Схемы успешных ответов завершены для всех обязательных JSON-операций: UUID, время с timezone, nullable поля, enum статусов, вложенные items/history и денежные строки с двумя знаками. Для CSV/XLSX объявлены корректные MIME, binary schema и attachment; ошибки описаны отдельно. Реальные успешные JSON каждого API дополнительно проверяются TypeAdapter/Pydantic в интеграционном fixture. Тела bank/logistics callback описаны в OpenAPI и валидируются после проверки HMAC по неизменённому raw body. Подписанное тело неверной структуры даёт 422.

## 6. Реализация бизнес-процессов

### 6.1. Покупка и двухбарьерный Inventory

Корзина хранится в Order DB. При checkout Order сохраняет устойчивый план Saga, получает адрес и актуальные карточки по gRPC, резервирует все SKU и только затем создаёт заказ, историю и outbox. Корзина очищается после успешного создания. Частичный отказ освобождает уже полученные резервы; recovery использует те же UUID и ключи.

Redis хранит доступный остаток и выполняет атомарный Lua DECRBY как быстрый фильтр. Второй барьер — условный UPDATE PostgreSQL и CHECK(0≤reserved≤stock). Резерв и outbox фиксируются одной транзакцией. SKU lock согласует резервирование, обновление и rebuild; после сбоя выполняется сверка с PostgreSQL вместо слепого INCRBY. При успехе оплаты одновременно уменьшаются stock и reserved; по истечении 15 минут резерв освобождается. Недоступность truth не разрешает продажу.

### 6.2. Оплата, проводки и возвраты

Payment получает сумму, валюту и владельца из Order по gRPC. Intent остаётся requires_action, пока клиент явно не подтвердит mock 3DS. PAN/CVV и реальные банковские реквизиты не принимаются. HMAC проверяется по raw body с timestamp; сопоставляются payment/order/RRN/amount/currency и event_id. Durable active intent, банк и SQL unique index защищают от повторного списания.

Ledger содержит положительный gross и отрицательную commission по snapshot позиции. До подтверждения оплаченного заказа проводки pending и недоступны для вывода. При возврате добавляются обратные проводки; payout резервирует баланс транзакционно, а отказ банка создаёт reversal. Advisory locks исключают параллельный двойной вывод. Поздняя успешная оплата после expiry компенсируется refund.

### 6.3. Доставка, отзывы и модерация

Каждый продавец видит и изменяет только свои позиции multimerchant-заказа. Подтверждение сборки и отгрузка меняют item_status; агрегированный статус следует всем позициям. Mock-логистика формирует подписанный callback доставки. Отзыв разрешён только покупателю на свою доставленную позицию, rating1–5, один отзыв на order_item_id. Catalog пересчитывает агрегат асинхронно после публикации/скрытия.

[Рисунок 5 – Новый реальный сценарий отчёта: pending до 3DS, затем paid→assembling→shipped→delivered, один charge, ledger и отзыв. Данные отфильтрованы без JWT.](review/assets/05-demo.png)

### 6.4. Каталог, кэш и финансовый экспорт

PostgreSQL хранит истину Catalog; реальный Elasticsearch обслуживает q, категории, цену, рейтинг, характеристики и пагинацию. Cache-aside TTL 60 s использует generation invalidation. Bulk refresh завершается до смены поколения; generation меняется после SQL commit рейтинга/inbox. Checkout повторно проверяет актуальный статус, поэтому eventual-выдача не разрешает купить blocked/archived товар. При ошибке ES используется явно обозначенный postgres_fallback.

| Изменение | Задержка, s | Цель |
| --- | --- | --- |
| review_rating | 0.1793 | ≤3 s; проверено |
| hidden_review_rating | 0.115 | ≤3 s; проверено |
| create_search_with_cached_empty_result | 0.1958 | ≤3 s; проверено |
| update_search | 0.1294 | ≤3 s; проверено |

Задержка измеряется от начала мутации до видимости результата через настоящий HTTP polling с шагом 50 ms, включая заранее закэшированный пустой поиск. Это четыре конкретных локальных измерения, не percentile под production-нагрузкой.

[Рисунок 6 – Реальные измерения create/update поиска и пересчёта рейтинга review/hide.](review/assets/14-catalog-time.png)

Необязательный docker-compose.replica.yml запускает настоящую PostgreSQL hot standby. Display reads Catalog направляются на неё только после replay актуального primary LSN; при lag/outage используется primary. Snapshot checkout и записи всегда используют primary. Проверены standby=true, запрет UPDATE, реальный HTTP Trace-ID чтения на реплике, stop/start и primary fallback. Основной профиль оставлен лёгким, на primary. Это не 3AZ и не синхронная репликация production.

[Рисунок 7 – Фактическая проверка read routing, read-only standby и fallback при её реальной остановке.](review/assets/15-pg-replica.png)

[Рисунок 8 – Экспорт исторической audit-партиции, сохранённый источник и отвергнутая подмена checksum. Это copy-only, не WORM.](review/assets/16-archive.png)

Реестр проводок фильтруется по датам/статусу. CSV и XLSX выдаются настоящими файлами с attachment и нужным MIME; тесты разбирают CSV и открывают XLSX через openpyxl. Комиссия заказа сохраняется snapshot и не меняется при последующем изменении категории.

## 7. Безопасность и надёжность

Пароли защищены Argon2id; refresh хранится хешем и ротируется одноразово; access JWT имеет TTL 15 минут. Роли и собственник проверяются владельцами доменов, клиентские role headers не считаются доверенными. Блокировка применяется к уже выданному JWT. Публичная регистрация admin запрещена; администратора создаёт seed.

AES-256-GCM использует отдельный env-ключ, случайный nonce и authentication tag. Зашифрованы webhook secret, synthetic card token, чувствительные поля адреса, снимки и replay-ответы. Gateway разрешает TLS 1.3 и отвергает TLS 1.2. Внутренние gRPC защищены service key, JWT actor, trace metadata и deadlines. Два Redis Lua limiter реализуют Token Bucket и Sliding Window; новый JWT того же actor не сбрасывает лимит.

Transactional outbox публикует событие только после ACK Kafka; business+outbox и inbox+side effect являются локальными транзакциями. Consumer groups раздельны, offsets подтверждаются после durable обработки. Post-commit cache invalidation повторяется при replay. Циклы фоновых задач восстанавливаются после перезапуска процессов.

[Рисунок 9 – Фактические темы Kafka и независимые consumer groups, полученные штатными CLI.](review/assets/08-kafka.png)

Notification хранит lease, расписание и историю в MongoDB. Подпись HMAC использует секрет подписки, URL разрешён только для mockCRM. Повтор 503 не считается успехом; остановка после 200 либо 10 попыток/24 часов. В тестах явно задан backoff 0.025 s; после проверки восстановлены 169 s/86400 s/10. Реального ожидания 24 часов в испытании не было.

[Рисунок 10 – Настоящие документы MongoDB:503, 503, 200 и отдельная исчерпанная доставка после 10 попыток.](review/assets/09-webhook.png)

Audit получает доменные события с UUID Trace-ID. Данные редактируются до публикации: пароли, raw tokens, секреты и адресные PII не включаются. Runtime-роль не является владельцем и не имеет UPDATE/DELETE/TRUNCATE. Это локальный append-only контроль; он не заменяет S3ObjectLock и трёхлетнее хранение.

[Рисунок 11 – События с общим Trace-ID и фактические права audit_app: изменение/удаление/очистка запрещены.](review/assets/10-audit.png)

Circuit breaker банка имеет таймаут 2 s, ограниченную параллельность 8, порог ошибок/таймаутов>15% и состояния closed/open/half-open. Проверены задержка, отказ и восстановление. Секреты находятся в локальном.env и не входят в Git или Docker build context.

## 8. Интеграционные и аварийные проверки

Для этого отчёта выполнен новый полный прогон через настоящий HTTPS Gateway и Docker: 45 passed, 2 skipped, 51.08 s. Использованы реальные gRPC, PostgreSQL, Redis, Kafka, Elasticsearch, MongoDB. Имена и результаты всех 47test cases перечислены в приложении Б. Ранние неудачные прогоны сохранены в PROGRESS; они не выдаются за успешные.

[Рисунок 12 – Фактический stdout нового общего pytest; XML integration-review.xml.](review/assets/06-pytest.png)

Flash-sale использует 100 разных покупателей и 100 конкурентных потоков с barrier. При stock 50 получены ровно 50 HTTP201 и 50 HTTP409; в SQLstock 50/reserved50/available0, oversell=false. Это тест инвариантов конкуренции, а не доказательство 1000 RPS.

[Рисунок 13 – Реальный итог конкурентного flash-sale100/50 из JSON теста.](review/assets/07-flash.png)

Два skipped — opt-in испытания crash-after-ACK и crash-between-reserve-and-order. В текущей сборке они повторно запускались отдельно с fault flags и завершились успешно:1 passed/6.36 s и 1 passed/21.49 s. В каждом случае проверены marker и настоящий Docker RestartCount0→1. Они не выдаются за обычные passed общего запуска.

Тот же runner реально отключил свой Kafka: заказ и unpublished outbox сохранились; после включения event обработан Audit ровно один раз. Затем полный stop/up сохранил данные семи SQL БД, KYC-файл, корзину, оплаченный заказ, остатки, ledger, audit, Mongo, ES, Redis и состояние mock банка. Все 4 сценария прошли за 187.68 s. Тома не удалялись, другие проекты не затрагивались.

[Рисунок 14 – Сохранённые результаты реального runner восстановления, исходное время указано в JSON.](review/assets/11-resilience.png)

[Рисунок 15 – Настоящие Redis AOF/replica и Elasticsearch cluster health; показаны выбранные поля команд.](review/assets/13-stores.png)

## 9. Производительность и NFR

Нагрузочные измерения выполнены последовательно на этом Mac:4 клиента, около 10 s на сценарий, пауза 0.1 s. Запросы идут через HTTPS Gateway. Latency checkout не включает подготовку корзины; p95/p99 считаются по успешным измеренным запросам. Ошибок запросов и подготовки 0. Сохранены исходные JSON, окружение и длительность.

| Сценарий | Запросов | RPS | p95, ms | p99, ms | Ошибок |
| --- | --- | --- | --- | --- | --- |
| catalog | 348 | 34.58 | 18.85 | 207.93 | 0 |
| checkout | 310 | 30.68 | 44.02 | 91.77 | 0 |
| replay | 356 | 35.2 | 19.38 | 22.41 | 0 |

[Рисунок 16 – Сохранённые фактические замеры каталога, checkout и replay при умеренной нагрузке.](review/assets/12-load.png)

| NFR и исходная цель | Локальный результат | Остаток |
| --- | --- | --- |
| NFR1:p95<150 ms, p99<300 ms@1000 RPS | Checkout30.68 RPS; p95=44.02, p99=91.77 ms | 1000 RPS не испытаны. |
| NFR2:SLA≥99.99%, 5000 RPS, CPU<70% | Health/restart/deadlines действуют | Нет autoscale, длительного SLA и измерения CPU на целевой нагрузке. |
| NFR3:TTL 24h, replay<50 ms | TTL 86400 проверен; replay p99=22.41 ms@35.20 RPS | 24h по настенным часам не ожидались; верхняя граница latency при production-нагрузке не доказана. |
| NFR4:PCI DSS Level1, AES256GCM, TLS 1.3, токенизация | AES/HMAC/Argon2/JWT/TLS и synthetic tokens проверены | PCI-сертификации и реального эквайринга нет. |
| NFR5:at-least-once, 24h, ≤10 попыток до 200 | Mongo/retry503→200/max10 проверены с 0.025 s | Реальные 24h не испытаны; обычные значения восстановлены. |
| NFR6:RPO0, 3AZ sync, RTO<30 s | Локальные restart, outbox, recovery, stop/up прошли | Нет 3AZ и productionfailover, гарантии RPO/RTO не доказаны. |
| NFR7:Trace-ID, immutable audit3 года | Сквозной Trace-ID; append-onlyACL и monthly partitions проверены | Нет WORMObjectLock и испытания retention3 года. |

Расчётные production-числа из СРС1 сохранены отдельно:2 млн DAU, 90 млнзапросов/сутки, около 1000 средних и 5200 пиковых RPS, 600 тысзаказов/сутки, 0.82 TB/год, канал 1Gbps, Redis≈39 GB и 30 серверов без Kafka/ES/Mongo. Это capacity planning, не измерения Mac. Противоречия 5000vs5200 RPS и CPU<70%vs72% в аварии сохранены и пояснены в CAPACITY.md.

## 10. Запуск и воспроизведение

Для чистого Mac нужны Docker Desktop с Compose v2, Python 3 и OpenSSL. setup создаёт локальные секреты и dev-сертификат, не перезаписывает существующие файлы. После запуска нужно дождаться готовности сервисов и завершения migrate/seed с кодом 0. Единственный host-порт —127.0.0.1:8443; данные сохраняются на именованных томах.

```text
python3 scripts/setup.py
docker compose config --quiet
docker compose up -d --build
docker compose ps --all
curl --cacert certs/dev.crt https://localhost:8443/health
# Swagger: https://localhost:8443/docs
docker compose run --rm --no-deps tests python -m scripts.demo
```

Демо-аккаунты:customer@demo.local, merchant@demo.local, merchant2@demo.local, pending@demo.local, admin@demo.local. Пароль синтетического стенда указан в README; реальные документы, карты и реквизиты в проект не загружаются.

```text
docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --no-deps notification
docker compose run --rm --no-deps tests pytest -q tests/integration tests/unit
python3 scripts/verify_resilience.py
# Вернуть обычное время webhook:
docker compose up -d --no-deps notification
# Остановка без удаления данных:
docker compose stop
# Возобновление:
docker compose up -d
```

Команды воспроизведения отчёта приведены в docs/review/README.txt. Скриншоты получены через Page.captureScreenshot отдельного headless Chrome с профилем внутри workspace. Рисунки 3–4 показывают работающий Swagger; остальные снимки фиксируют локальные страницы с подлинным stdout, JSON или фактической схемой. Способ получения изображений указан, чтобы отличать их от снимков окна Terminal или Docker Desktop. Команды, коды завершения, время и SHA256 доказательств сохранены в manifest.

## 11. Исправленные ошибки

| Проблема | Исправление и проверка |
| --- | --- |
| Ожидание соединений SQL-пула в Saga | Финальная транзакция использует существующее соединение; checkout и flash-sale прошли. |
| 503 при подготовке покупателей | Argon2 вынесен из SQL-транзакции и ограничен четырьмя слотами. Подготовка идёт в 4 потока; сам checkout остаётся конкурентным на 100 потоках. |
| Частый опрос Redis для горячего SKU | Добавлена локальная очередь перед Redis lock; окончательный SQL-барьер сохранён. |
| Нагрузка healthcheck Kafka | Интервал 20 s, heap диагностической CLI16–64MiB; настоящая проверка готовности сохранена. |
| Задержки ES и кэширование пустого поиска | Bulk refresh предшествует смене поколения кэша после commit. Новая регрессия заранее закэшированного пустого поиска прошла. |
| Второй JWT отсутствовал в тестовом fixture | Добавлен повторный login; лимит привязан к actor/IP. |
| Compose --wait считал завершение seed с кодом 0 ошибкой | Runner отдельно проверяет running/healthy и завершение migrate/seed с кодом 0. |

При сборе отчёта системный Python macOS с LibreSSL не смог установить TLS 1.3. Для проверки с Mac использован curl с devCA. Контейнерный тест подтвердил TLS 1.3 и отказ подключения по TLS 1.2.

## 12. Сверка завершённости и границы локального стенда

| Пункт | Фактическое состояние | Что требуется |
| --- | --- | --- |
| Удалённый репозиторий | Git локальный; remote/URL отсутствуют | Публикация запрещена без отдельного разрешения §0.5. Подготовлен локальный комплект для сверки; URL не выдумывается. |
| Ответы OpenAPI | Закрыто: response/error DTO, MIME, callback schemas и проверка фактических JSON | Проверено общим pytest; реализации в services/gateway/responses.py и shared/callbacks.py. |
| Реплика Catalog | Закрыто локально: отдельный профиль hot standby, LSN guard и primary fallback | Реальное испытание scripts/verify_replica.py прошло; production failover не заявляется. |
| Cold archive>1 года и WORM3 года | Реализован copy-only exporter с integrity test; S3/WORM и hot eviction отсутствуют | §7 допускает документированный план: DEPLOYMENT.md. Для production нужны S3 retention и проверенное восстановление. |
| Production:3AZ/SLA/scaling/PCI | Один локальный узел; цели сохранены | Отдельное production-внедрение и приёмочные испытания. |
| Задержка каталога 2–3 s | Закрыто локально: четыре измерения create/update/review/hide <3 s | Production lag под целевой нагрузкой требует отдельного испытания. |

Локальная практическая реализация охватывает обязательные процессы и бизнес-сценарии СРС2. Реальные проверки подтверждают согласованность схемы, защиту ролей, конкурентный резерв, явный 3DS, проводки, доставку, отзывы и восстановление после выбранных сбоев. Оснований объявлять выполненными все production требования СРС1 нет. Эта версия предназначена для проверки владельцем; незакрытые пункты не скрыты за общим статусом «готово».

## Приложение А. Фактические ERD

Изображения построены из системного каталога работающего PostgreSQL. Синие заголовки обозначают исходные таблицы; коричневые — добавленные registry. NN=NOT NULL. Для читаемости здесь показаны исходные таблицы и registry, а остальные технические таблицы иточные PK/unique/CHECK/indexes находятся вполных*-physical.dbml. Логические межсервисные UUID связи приведены в logical.dbml; они не являются cross-DBFK.

[Рисунок 17 – Фактические поля и локальные FK auth_db. Источник: schema-actual.json и auth-physical.dbml.](review/assets/20-auth-erd.png)

[Рисунок 18 – Фактические поля и локальные FK merchant_db. Источник: schema-actual.json и merchant-physical.dbml.](review/assets/21-merchant-erd.png)

[Рисунок 19 – Фактические поля и локальные FK catalog_db. Источник: schema-actual.json и catalog-physical.dbml.](review/assets/22-catalog-erd.png)

[Рисунок 20 – Фактические поля и локальные FK inventory_db. Источник: schema-actual.json и inventory-physical.dbml.](review/assets/23-inventory-erd.png)

[Рисунок 21 – Фактические поля и локальные FK order_db. Источник: schema-actual.json и order-physical.dbml.](review/assets/24-order-erd.png)

[Рисунок 22 – Фактические поля и локальные FK payment_db. Источник: schema-actual.json и payment-physical.dbml.](review/assets/25-payment-erd.png)

[Рисунок 23 – Фактические поля и локальные FK audit_db. Источник: schema-actual.json и audit-physical.dbml.](review/assets/26-audit-erd.png)

## Приложение Б. Реестр тестов и доказательств

| Тест | Результат |
| --- | --- |
| test_01_openapi_exact_operations | passed |
| test_02_complete_workflow_all_35_operations | passed |
| test_catalog_cached_empty_search_refreshes_after_index_commit | passed |
| test_signed_malformed_callback_is_422 | passed |
| test_03_security_input_and_ownership | passed |
| test_04_idempotency_concurrent_durable_and_payment_locks | passed |
| test_05_flash_sale_100_concurrent_real_checkouts | passed |
| test_06_expiry_late_payment_refund_and_redis_rebuild | passed |
| test_07_audit_trace_and_outbox_replay | passed |
| test_08_partial_checkout_compensation_and_failed_payment | passed |
| test_closed_partition_archive_and_tamper_detection | passed |
| test_outbox_ack_crash_restart_dedup | skipped |
| test_tls13_only | passed |
| test_webhook_retry_and_max_attempts_persisted_mongo | passed |
| test_rate_limit_token_bucket_and_sliding_window | passed |
| test_payout_concurrency_and_failed_reversal | passed |
| test_bank_circuit_breaker_fail_delay_recover | passed |
| test_blocked_archived_checkout_and_cache_invalidation | passed |
| test_crash_between_reserve_and_order_recovers | skipped |
| test_source_columns_types_nullability[auth] | passed |
| test_source_columns_types_nullability[merchant] | passed |
| test_source_columns_types_nullability[catalog] | passed |
| test_source_columns_types_nullability[inventory] | passed |
| test_source_columns_types_nullability[order] | passed |
| test_source_columns_types_nullability[payment] | passed |
| test_source_columns_types_nullability[audit] | passed |
| test_role_isolation[auth] | passed |
| test_role_isolation[merchant] | passed |
| test_role_isolation[catalog] | passed |
| test_role_isolation[inventory] | passed |
| test_role_isolation[order] | passed |
| test_role_isolation[payment] | passed |
| test_role_isolation[audit] | passed |
| test_audit_append_only[UPDATE audit_logs SET payload=NULL WHERE false] | passed |
| test_audit_append_only[DELETE FROM audit_logs WHERE false] | passed |
| test_audit_append_only[TRUNCATE audit_logs] | passed |
| test_audit_append_only[UPDATE audit_registry SET created_at=now() WHERE false] | passed |
| test_audit_append_only[DELETE FROM audit_registry WHERE false] | passed |
| test_audit_append_only[TRUNCATE audit_registry] | passed |
| test_audit_child_partitions_append_only | passed |
| test_monthly_partition_pruning_and_global_uuid[order-orders] | passed |
| test_monthly_partition_pruning_and_global_uuid[audit-audit_logs] | passed |
| test_named_constraints_and_single_success | passed |
| test_registry_global_identity_and_no_orphan | passed |
| test_aes_random_nonce_authenticated_roundtrip | passed |
| test_decimal_rounding | passed |
| test_signature_binds_timestamp_and_raw_bytes | passed |

Файлы доказательств находятся локально и игнорируются Git. В опубликованных в отчёте фрагментах нет JWT и секретов. Контрольные суммы позволяют сопоставить таблицы отчёта с исходными результатами; для независимой проверки приведены команды повторного запуска.

| Артефакт | SHA256 |
| --- | --- |
| integration-review.xml | 54f229e33c9111b532cb258739b308755a79c6c03e4cbf1dd674e70bfb6ee175 |
| outbox-verified.xml | ab96d05697045a68dd25f35f3be125de9e98590f432beb5ac101695e44b8f4a8 |
| saga-verified.xml | 823a36241601fd9c996bf5e684d90fa8a608877e6713ecc19ff07b703941fe4f |
| resilience-all.json | b7b5f146d48efee8adf3e1292758786241efde00c9d32a12a80bc66eb09fcc6c |
| flash-summary.json | 0a3b54559a752070931a32d3190f2cb7fa2cb2206ac2983db2a873eba579f670 |
| load-catalog.json | c44d96cdbdd0abf10a8e7511ebc030949ee66f578ee3c7ebb86100cc897652ca |
| load-checkout.json | 3508cab0b1feafcdd22ba4441e9c6eddef7808f0d56a87aaf66e59f5286ab996 |
| load-replay.json | c8d12c0ceeaa725ea11e0d901abc62de6b3a2b9302ccc8c8062b9a62162dd3f8 |
| api-coverage.json | 37f891225c69eccbf40dca8308bb1d79067d46b33589d3f9d9fd7c987471be00 |
| catalog-visibility.json | bad48e8c38d95c51b21f84a5b3d2d3bf75a74770d77b2ad6a28dc96ae0b686ba |
| replica-summary.json | 8086e7a8bd3fc0e68bc5290f416cf0a110f0559439a463f316868cbd8df73df8 |
| archive-summary.json | db69f5112c12b7aed062750426b6cb96c93863ca07523aa60c487524de4fcac9 |

## Источники и материалы проверки

1. CODEX_TASK.md, разделы 0–9: функциональные требования, топология, ERD, API, NFR, состав сдачи и критерии завершения. Этот документ подтверждён владельцем как регламент для проверки.

2. Исходный СРС1: приватный original.docx, полный извлечённый текст и девять технических диаграмм. Технические PNG сверены по SHA256 с вложениями DOCX. Титульный лист, персональные данные и исходные изображения в отчёт не включены.

3. AGENTS.md: рабочие ограничения проекта и требования к приватности. Исходные документы не редактировались; работа велась только в workspace.

4. Реализация: Dockerfile, docker-compose.yml, proto/marketplace.proto, services/, shared/, migrations/, tests/. Проектные решения и трассировка: REQUIREMENTS.md, COMPLIANCE.md, DECISIONS.md, ARCHITECTURE.md и CAPACITY.md.

5. Фактические материалы: JUnit XML, JSON аварийных и нагрузочных проверок, schema-actual.json, physical DBML, протокол команд и 23 снимка Chrome. Контрольные суммы включены выше и в manifest.json; команды воспроизведения — в README.txt этого комплекта.
