# Инженерные решения и различия с исходной моделью

1. Локально один PostgreSQL с семью БД и отдельными runtime/migration ролями. Это разрешённая логическая изоляция, а не общие таблицы. Kafka KRaft, ES, Mongo и Redis — настоящие отдельные контейнеры. Локальная конфигурация не доказывает SLA, Multi-AZ, PCI DSS или показатели нагрузки СРС1.
2. PostgreSQL требует включения времени в PK RANGE-таблицы. В orders/audit_logs сохраняются все исходные колонки, физический PK `(id, created_at)`. Дополнительные UUID registry гарантируют глобальную идентичность; составной FK связывает строку со временем registry, deferred constraint trigger исключает registry без строки. FK позиций/истории идут в order_registry. Эти изменения явно отражаются в DBML.
3. Gateway использует общий Token Bucket и отдельный Sliding Window для auth/cart. Оба атомарны в Redis Lua, настройки раздельные. Scope — IP и проверенный subject JWT; новый токен того же пользователя не сбрасывает лимит. Невалидные JWT остаются в anonymous scope.
4. Суммы вычисляются Decimal и хранятся NUMERIC; API возвращает строки с двумя знаками. Валюта демо KZT. Второй способ получения — pickup; адрес в обоих случаях принадлежит покупателю и сохраняется снимком.
5. Дополнительные таблицы для надёжности: outbox в Auth/Merchant/Catalog, inbox в Inventory/Payment/Catalog, checkout_sagas и durable idempotency в Order, payment_requests и payment_callbacks, payout_requests в Payment, UUID registry в Order/Audit. Внешние mock-сервисы хранят состояние в собственном SQLite-файле на отдельном Docker volume; SQLite используется только во внешних mock, никогда вместо доменных PostgreSQL.
6. Дополнительные API: mock challenge подтверждения, отгрузка/подписанная доставка, безопасная загрузка/чтение KYC и health. Они дополняют 35 исходных операций.
7. Приватные исходники, env, ключи и артефакты с чувствительными данными исключены из build context и Git. Демонстрационные аккаунты синтетические.

## Enum и ограничения

Исходные имена enum сохранены. Минимальные значения реализации:

| Enum | Значения |
|---|---|
| user_role | customer, merchant, admin |
| user_status | active, provisioning, blocked |
| merchant_status | pending, active, rejected |
| doc_status | pending, approved, rejected |
| product_status | draft, active, archived, blocked |
| review_status | visible, hidden |
| reservation_status | reserved, confirmed, expired, released |
| order_status | pending, paid, assembling, shipped, delivered, failed, cancelled, refunded |
| item_status | pending, paid, assembling, shipped, delivered, cancelled, refunded |
| payment_status | pending, requires_action, succeeded, failed, refunded, blocked |
| txn_type | gross, commission, refund, payout, payout_reversal |
| txn_status | posted, pending, failed |
| payout_status | pending, processing, succeeded, failed |
| alert_status | open, resolved, blocked |

`provisioning` предотвращает вход merchant до создания профиля; registration_jobs хранит задание для восстановления через gRPC. Необязательные поля исходника сохраняют nullability. Дополнительные CHECK: положительная цена/платёж/вывод/резерв, комиссия 0–100, агрегат рейтинга 0–5 и неотрицательный count. Добавлены unique cart+product, reservation order+inventory, registry customer+idempotency, один active intent на заказ и ledger payment+item+type. `uq_payment_succeeded` сохранён буквально.

## Технические таблицы и методы

- Auth: outbox_events и registration_jobs (идемпотентная регистрация профиля без cross-DB SQL).
- Merchant: outbox_events (KYC/webhook audit).
- Catalog: outbox_events, processed_events (индекс/агрегаты/audit).
- Inventory: processed_events; исходный outbox сохранён.
- Order: order_registry, checkout_sagas, shipments, delivery_callbacks; исходные outbox и processed_events сохранены.
- Payment: processed_events, payment_requests, payment_callbacks (редактированный payload), payment_snapshots (только позиции/владелец), payout_requests (ключ, fingerprint, AES demo IBAN).
- Audit: audit_registry (глобальный event UUID, дедуп между партициями).
- schema_migrations в каждой БД — метаданные версии/checksum, runtime прав не имеет. Дочерние месячные partitions не считаются исходными таблицами.

Дополнительные публичные маршруты: POST `/v1/mock-bank/challenges/{id}/confirm`, POST `/v1/merchant/orders/{id}/dispatch`, POST `/v1/mock-logistics/{id}/deliver`, POST `/v1/logistics/webhook`, GET `/v1/merchant/documents/{id}` (только admin) и GET `/health`. KYC — multipart PDF/PNG максимум 2 MiB с серверным UUID имени, в обход пути клиента. Дополнительных публичных debug/control routes нет.

Банк сериализует intent по order UUID и идемпотентному payment UUID; Payment дополнительно блокирует order advisory lock и хранит связи всех клиентских ключей с intent. Callback проверяет HMAC по raw bytes, timestamp ±300 s, все идентификаторы/сумму/валюту/RRN и уникальность event. Повтор неизменённого подписанного callback безопасен; изменение того же event конфликтует. Внешние mock используют собственные SQLite volumes только для хранения поведения внешней системы, а не доменного состояния marketplace.

Проводки: gross положительный, commission отрицательный, баланс — сумма posted. До `order.status_changed=paid` проводки pending, поэтому поздняя оплата с компенсацией не разрешает вывод. Refund возвращает net обратной проводкой; payout сразу резервирует баланс отрицательной posted проводкой, внешняя ошибка создаёт payout_reversal. Стабильные UUID и advisory locks предотвращают повторный вывод и двойную компенсацию. Карточные PAN/CVV и настоящие IBAN не поддерживаются.

Redis inventory: distributed SKU lock согласует Lua/SQL/rebuild/release; условный SQL UPDATE и CHECK остаются последним барьером. Lua уменьшает доступный остаток до транзакции. При исключении и периодически после crash выполняется чтение PostgreSQL под тем же SKU lock, без слепого INCRBY. Это более консервативная локальная синхронизация, чем высоконагруженный versioned pipeline; её latency нужно измерять отдельно. Redis недоступен → 503, не fail-open. Резерв по умолчанию 900 s; TTL настраивается явно только env.

AES-256-GCM: version v1, случайный 12-byte nonce, встроенный tag, дополнительный authenticated context. Зашифрованы webhook secret, synthetic card_token, street/house/apartment/postal_code, shipping_address JSON и durable/cache replay заказа. Email/city остаются доступными для поиска. Argon2id использует 19 MiB/2 прохода; максимум 4 одновременные hash/verify операции в маленьком контейнере, без удержания SQL connection во время вычисления.

Gateway подключён к отдельной edge bridge network для Docker Desktop port forwarding и к internal private network для сервисов. Только loopback 127.0.0.1 публикует 8443. Docker Hub official Elasticsearch 8.17.10 выбран после проверки ARM64 manifest; vendor registry той же версии загружался неприемлемо медленно. Источники образов: [Docker Official Images](https://github.com/docker-library/official-images), [Kafka 3.9.1](https://kafka.apache.org/39/getting-started/docker/), [Elastic Dockerfiles](https://github.com/elastic/dockerfiles). Manifest digests закреплены в Compose и Dockerfile; полный Python dependency lock — requirements.lock.txt.

## Production границы

Catalog индексируется bulk-запросом с одним refresh на событие, затем после SQL commit рейтинга/inbox меняется generation Redis. Это устраняет две гонки: кэширование пустой выдачи до ES refresh и старого рейтинга до SQL commit. Post-commit invalidation повторяется и при inbox replay, поэтому сбой Redis после commit не пропускает инвалидизацию. Событие Kafka подтверждается только после этого шага. Испытание заранее закэшированного пустого поиска выполняется через настоящий Gateway/ES/Redis.

Compose2.39.2 может вернуть ошибку `up --wait` для seed, завершившегося с кодом0 и не являющегося dependency другого сервиса. Runner проверяет readiness отдельно:20долгоживущих процессов running/healthy, migrate/seed Exited0. Это не замена healthchecks ожиданием фиксированного времени.

Single-node PostgreSQL/Kafka/ES/Mongo локально и Redis replica на одном Mac не дают 3 AZ или гарантированных RPO/RTO/SLA. Основной Catalog использует primary. Необязательный docker-compose.replica.yml реализует настоящую streaming hot standby и read routing через shared.db.read_db: display reads допускаются на standby только после replay текущего primary LSN; при lag/ошибке используется primary. Snapshot checkout и записи остаются на primary. Реальный scripts/verify_replica.py проверил routing, запрет UPDATE, HTTP Trace-ID и stop/start fallback. Это asynchronous реплика одного Mac, не синхронный quorum3AZ.

scripts/archive.py экспортирует закрытые месячные partitions старше года в gzip JSONL с manifest/count/SHA256; Order включает items/history. Экспорт READ ONLY REPEATABLE READ, не перезаписывает файлы и не удаляет hot данные/registry; реальный test_archive.py проверил источник и отказ при повреждении архива. S3 Object Lock/WORM, автоматическое расписание выгрузки/eviction, autoscaling и production failover не реализованы. План deployment и восстановительных испытаний находится в ARCHITECTURE.md. Такой workflow нельзя считать выполненным локальным append-only ACL или checksum.

## Принудительная блокировка платежа

Административное решение fraud alert со статусом blocked блокирует ещё не завершённый payment intent, запрещает challenge HTTP409 и публикует payment.failed в том же SQL commit. Order освобождает резерв. Поздний подписанный success банка компенсируется идемпотентным refund; статус остаётся blocked, проводки продавца не создаются. Callback сохраняется для дедупликации, повтор безопасен. Это исправляет обнаруженный при финальной проверке разрыв между статусом fraud и фактическим списанием; исходные API и схема сохранены. Реальная проверка — tests/integration/test_admin_block.py.

## Frontend (12.12.2026)

React/TypeScript/Vite/React Router размещены в frontend/. Nginx обслуживает только сборку во внутренней сети на 8080, без host port и доступа к данным. Gateway сохраняет TLS 1.3 на 8443 и проксирует GET статики/SPA во frontend. /v1, /health, /docs, /redoc и /openapi.json не перехватываются SPA fallback. CSP запрещает сторонние скрипты и изображения; иллюстрации локальные SVG. Документация Vite/React Router/Playwright: https://vite.dev/guide/, https://reactrouter.com/start/declarative/installation, https://playwright.dev/docs/test-use-options. Зависимости и образы закреплены; production frontend не содержит Node/npm.

Исходные 35 операций не изменены. Объективно необходимые дополнения только чтения:

| GET | Владелец | Проверка |
|---|---|---|
| /v1/categories | Catalog | Публичный список категорий и комиссии |
| /v1/products/{id}/reviews | Catalog | Только visible и активный товар, пагинация |
| /v1/products/{id}/availability | Inventory после проверки Catalog | Только число доступных единиц, снимок; резерв остаётся в checkout |
| /v1/merchants/{id} | Merchant | Только id/store_name/status; без юридических данных |
| /v1/merchant/profile | Merchant | JWT merchant, только собственный профиль |
| /v1/merchant/products | Catalog | JWT merchant, активная KYC, только свои, пагинация |
| /v1/merchant/documents | Merchant | JWT merchant, только свои метаданные |
| /v1/merchant/inventory/{product_id} | Inventory | JWT merchant, проверка владельца в Catalog |
| /v1/admin/products | Catalog | JWT admin, пагинация |
| /v1/admin/reviews | Catalog | JWT admin, пагинация |

Все обращения идут через Gateway → gRPC; новых SQL-таблиц/миграций и связей между БД нет. Административные чтения и существующие мутации проходят Gateway → Admin BFF → владелец домена с проверкой admin на каждом уровне.

Токены хранятся в sessionStorage отдельной вкладки; единственный refresh на параллельные 401 вращает refresh token. Выход очищает локальную сессию: в исходном API нет серверного logout/revoke, поэтому ранее скопированный токен сохраняет исходный срок действия. В production предпочтителен серверный BFF с HttpOnly cookie; добавление его сейчас изменило бы модель авторизации. Клиент не выводит JWT. Доступ дополнительно проверяет Gateway/домен; UI guards не заменяют RBAC.

Деньги считаются в целых тиынах BigInt; в запросах передаются десятичные строки. Checkout/payment/payout используют устойчивый ключ на пользователя, операцию и fingerprint в sessionStorage. Повтор при неопределённом сетевом результате сохраняет ключ. Ref-lock блокирует повторный клик до React rerender. Статус заказа опрашивается каждые 2,5 секунды с остановкой на завершении/скрытой вкладке. 3DS требует отдельного клика, никаких PAN/CVV.

У адресов нет edit/delete API: UI позволяет список и добавление. Merchant orders API возвращает только paid/assembling/shipped, поэтому кабинет честно показывает очередь обработки, а не полную историю продаж. Локальные иллюстрации выбираются из набора SVG; внешний image URL заменяется локальной заглушкой, работа не зависит от стороннего хостинга. Настройки webhook допускают только исходный mock CRM allowlist. Доставка через отдельную кнопку явно обозначена как demo и вызывает существующий подписанный mock callback.

## Финальная подготовка V2 (12.12.2026)

Главная страница открывает явно подписанную демовитрину: серверный attributes-фильтр `showcase=ryadom` выбирает8товаров. Переключатель «Открыть полный каталог» показывает все активные записи, включая исторические тестовые. Названия не используются для скрытия. Поиск, фильтры, total и пагинация рассчитываются существующим API. Для нового товара продавец может добавить характеристику `showcase=ryadom`, чтобы включить его в демовитрину. Обычные товары доступны в полном каталоге. Повтор seed сохраняет цены, изображения, UUID и остатки.

Магазины demo-продавцов называются «Рядом Техника» и «Дом и свет»; основной товар Quiet принадлежит merchant@demo.local. Все5demo-аккаунтов доступны. У pending@demo.local активна авторизация, но профиль продавца ожидает KYC.

Карточка товара повторно читает серверные рейтинг и отзывы каждые2секунды. Раньше однократный снимок агрегата мог устареть, пока Kafka уже публиковала новый отзыв. Локального вычисления рейтинга нет. Новые тесты ожидают серверные5,00/1 после отзыва и0 после hide.

Новые проверки V2: backend47passed/2skipped/46,62с; Playwright7/7/24,0с; без HTTP mocks. Два crash-теста не запускались. Chrome desktop/mobile проверены; Safari/Firefox не проверялись. Новый единый отчёт подготовлен отдельно от неизменённых оригиналов SRS2_SUBMISSION. GitHub не обновляется.
