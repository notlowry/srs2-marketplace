# СРС2: высоконагруженный онлайн-маркетплейс

Учебный маркетплейс по архитектуре СРС1: отдельные сервисы, семь PostgreSQL БД, настоящий gRPC, Kafka, Redis, Elasticsearch и MongoDB. В локальной ветке frontend/marketplace-ui добавлен русскоязычный React/TypeScript интерфейс «Рядом»: каталог, покупка с 3DS, кабинеты продавца и администратора. Магазин, API и Swagger доступны через единый HTTPS Gateway. Эти изменения пока не опубликованы на GitHub. Статус фактических проверок: [PROGRESS](docs/PROGRESS.md), [матрица](docs/REQUIREMENTS.md), [соответствие](docs/COMPLIANCE.md), [отчёт](docs/REPORT.md).

Проверено 12.12.2026: **Playwright 7/7, 23,7 с**, Chrome1440×900 и390×844; **backend47passed,2skipped,46,63с**, включая новый тест дополнительных GET/RBAC. TypeScript/Vite, npm audit, ARM64 Docker и разбор CSV/XLSX прошли. Текущие доказательства — `artifacts/public/frontend/` (локально, не Git).

Предыдущая backend-проверка 27.11.2026: **46 passed, 2 skipped, 46,46 с**. Оба аварийных теста прошли отдельно с реальным перезапуском Docker. Kafka outage и stop/up всех хранилищ прошли; четыре сценария заняли 187,13 с. Flash-sale100/50: ровно50 успешных checkout, oversell отсутствует. Production NFR остаются целями.

[Простая инструкция демонстрации](DEMO_GUIDE.md). Финальный академический отчёт DOCX/PDF и записка соответствия находятся вне workspace: `../SRS2_SUBMISSION/`. Исходный текст отчёта — [REPORT](docs/REPORT.md). Предыдущие материалы сохранены в `../SRS2_ARCHIVE/`; они не требуются для запуска скачанного кода. Публичный репозиторий: [https://github.com/notlowry/srs2-marketplace](https://github.com/notlowry/srs2-marketplace).

## Запуск на чистом Mac с Apple Silicon

Нужны Docker Desktop с поддержкой Compose v2, Python3 и OpenSSL из macOS, VS Code по желанию. Контейнер приложения работает на Python3.12; системный Python3.9 годится для setup. Образы закреплены по version+manifest digest, все проверены на ARM64. Для Docker доступно около8 GiB RAM; уменьшенные JVM heaps указаны в Compose. Другие проекты останавливать не требуется, однако их потребление памяти влияет на скорость.

```sh
git clone https://github.com/notlowry/srs2-marketplace.git
cd srs2-marketplace
python3 scripts/setup.py
docker compose version
docker info
docker compose config --quiet
docker compose up -d --build
docker compose ps --all
docker compose logs migrate seed
```

`setup.py` не перезаписывает существующие `.env` и ключи. Для чистой копии создаёт отдельные случайные пароли app/migrator ролей, JWT, service/HMAC/AES ключи и self-signed сертификат с SAN localhost/gateway. Private key не входит в образ/Git. При занятости8443 поменяйте только GATEWAY_PORT в локальном .env и повторите запуск.

Compose запускает миграции автоматически до приложений; seed — после readiness Auth/Merchant/Catalog/Inventory. Нужна готовность seed (Exited0), а не только запущенные контейнеры. Повторный запуск сохраняет данные, seed не сбрасывает остатки и не создаёт повторные аккаунты. Новые месячные partitions поддерживает maintenance job.

Маркетплейс: [https://localhost:8443/](https://localhost:8443/). Локальная помощь и demo-аккаунты: [https://localhost:8443/demo](https://localhost:8443/demo). Swagger: [https://localhost:8443/docs](https://localhost:8443/docs), OpenAPI: [https://localhost:8443/openapi.json](https://localhost:8443/openapi.json). Для браузера подтвердите доверие локальному self-signed сертификату либо импортируйте `certs/dev.crt` вручную. curl умеет проверять его без отключения проверки TLS:

```sh
curl --cacert certs/dev.crt https://localhost:8443/health
```

Gateway разрешает только TLS1.3; это проверяет контейнерный integration test, включая отказ TLS1.2. Встроенный macOS curl в данной среде успешно согласует TLS1.3 автоматически, но не поддерживает принудительный флаг `--tlsv1.3` (exit4), поэтому выше он не используется.

## Frontend и дополнительная витрина

После обычного `docker compose up -d --build` интерфейс работает без отдельных npm-процессов. Compose автоматически запускает seed-frontend после обычного seed и готовности Gateway: он добавляет восемь наглядных товаров двух demo-продавцов. При необходимости его можно безопасно повторить вручную:

```sh
docker compose run --rm --no-deps tests python -m scripts.seed_frontend
```

Команда идемпотентна: не удаляет товары, не сбрасывает остатки и не перезаписывает цены. Нужен завершившийся seed и здоровый Gateway. Откройте https://localhost:8443/, войдите покупателем, найдите «Наушники Quiet». Дальше интерфейс сам передаёт UUID, JWT и ключи идемпотентности. Полный сценарий защиты на 5–7 минут — [DEMO_GUIDE.md](DEMO_GUIDE.md).

`frontend/src/`: `api.ts` — единый API client, refresh и деньги BigInt; `types.ts` — контракты; `auth.tsx` — вход/регистрация/роли; `catalog.tsx` — витрина; `customer.tsx` — корзина/адреса/заказы/оплата; `seller.tsx` — кабинет продавца; `admin.tsx` — администрация; `ui.tsx`/`styles.css` — общие элементы и адаптивная вёрстка. `frontend/public/images/` содержит локальные SVG. `frontend/Dockerfile` собирает Vite на Node и оставляет только статику в Nginx (64 МиБ). Внешний порт публикует только Gateway. Необходимые дополнительные GET перечислены в [DECISIONS](docs/DECISIONS.md).

Для разработки/браузерных тестов нужен Node 24+ и Chrome; для обычного запуска Node на Mac не требуется:

```sh
cd frontend
npm ci
npm run build
npm run test:e2e
```

Playwright использует установленный Google Chrome и настоящий HTTPS стенд, без подмены сетевых ответов. Создаёт отдельные тестовые сущности. XML/JSON и скриншоты — `artifacts/public/frontend/`, игнорируются Git. Ноябрьские backend проверки выше относятся к прежнему состоянию; текущие результаты и ограничения frontend этапа записаны в [PROGRESS](docs/PROGRESS.md). Академические DOCX/PDF сохраняются без изменений; предложения — [FRONTEND_REPORT_ADDENDUM](docs/FRONTEND_REPORT_ADDENDUM.md).

## Аккаунты и демонстрация

Только синтетические демо-данные. Общий пароль: `Demo-Password-2026!`.

| Email | Назначение |
|---|---|
| customer@demo.local | Покупатель |
| merchant@demo.local | Продавец с одобренной KYC |
| merchant2@demo.local | Второй одобренный продавец |
| pending@demo.local | Ожидает KYC; создание товаров запрещено |
| admin@demo.local | Администратор, создан seed |

Получение JWT (jq можно заменить Python):

```sh
TOKEN=$(curl --cacert certs/dev.crt -sS https://localhost:8443/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"customer@demo.local","password":"Demo-Password-2026!"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')
curl --cacert certs/dev.crt -H "Authorization: Bearer $TOKEN" https://localhost:8443/v1/orders
curl --cacert certs/dev.crt 'https://localhost:8443/v1/products?category_id=1&min_price=10&min_rating=0&attributes=%7B%22color%22%3A%22black%22%7D&limit=20&offset=0'
```

`attributes` — JSON object строка→строка, URL encoded. Методы получения заказа: courier и pickup. Для обоих нужен собственный address_id. Корзина и цены определяются сервером. Тела двух исходных методов строго сохранены:

```sh
curl --cacert certs/dev.crt -X POST https://localhost:8443/v1/orders \
  -H "Authorization: Bearer $TOKEN" -H 'Idempotency-Key: unique-demo-order-1' \
  -H 'Content-Type: application/json' \
  -d '{"delivery_method":"courier","address_id":"UUID_ВАШЕГО_АДРЕСА"}'
curl --cacert certs/dev.crt -X POST https://localhost:8443/v1/payments/intents \
  -H "Authorization: Bearer $TOKEN" -H 'Idempotency-Key: unique-demo-payment-1' \
  -H 'Content-Type: application/json' -d '{"order_id":"UUID_ЗАКАЗА"}'
```

Ответ intent содержит `challenge_url`; POST по нему с `{"method":"mock_tok_success"}` подтверждает mock3DS. До него списания нет. Альтернативный способ — `mock_alt_success`; отказ — `mock_tok_fail`; антифрод — `mock_tok_fraud`. PAN/CVV не принимаются. На вывод принимаются только счета вида `DEMO-KZ-12345678`, суффиксFAIL демонстрирует отказ выплаты. Нужен Idempotency-Key и на вывод.

Полный сценарий создаёт адрес/товар, остаток, заказ, подтверждает3DS, ждёт Kafka, подтверждает сборку, отправляет в mock логистику, принимает подписанную доставку и публикует отзыв:

```sh
docker compose run --rm --no-deps -e BASE_URL=https://gateway:8443 tests python -m scripts.demo
```

Загрузка KYC — multipart, поля doc_type и file(PDF/PNG≤2MiB); файл сохраняется на отдельном volume, URL доступен только admin через JWT. Он виден в очереди KYC. Webhook demo допускает URL `http://mock-merchant-crm:8000/webhooks/<namespace>` и секрет≥16символов. CRM настраивается только внутри private network через закрытый `/control` с DEMO_CONTROL_KEY; пример дан в интеграционном тесте. Эти управляющие mock endpoints не публикуются на host. Не загружайте настоящие документы/банковские данные в учебную среду.

## Сервисы и порты

| Сервис | Процесс/хранилище | Внутренний порт | Публикация |
|---|---|---|---|
| gateway | FastAPI, TLS1.3, JWT/RBAC, Redis limits/idempotency |8443|127.0.0.1:8443|
| auth | gRPC; auth_db |50051|нет|
| merchant | gRPC; merchant_db |50051|нет|
| catalog | gRPC; catalog_db, ES, Redis |50051|нет|
| order | gRPC, Saga; order_db |50051|нет|
| inventory | gRPC, Lua; inventory_db, Redis |50051|нет|
| payment | gRPC, ledger; payment_db |50051|нет|
| notification | Kafka/scheduler; MongoDB |50051 health|нет|
| audit | Kafka; audit_db append-only |50051 health|нет|
| admin-bff | gRPC без БД |50051|нет|
| mock-bank, mock-merchant-crm, mock-logistics | отдельные внешние FastAPI mocks, собственные volumes |8000|нет|
| postgres, redis/replica, kafka, elasticsearch, mongo | реальные хранилища |5432,6379,9092,9200,27017|нет|
| migrate, seed, maintenance | отдельные технические jobs |—|нет|

[HLD и взаимодействия](docs/ARCHITECTURE.md), [исходные и физические ERD](docs/erd/), [решения и enum](docs/DECISIONS.md), [production sizing](docs/ARCHITECTURE.md).

## Проверки

```sh
# Ускоряется только retry clock webhook; production defaults остаются 169s/24h/10.
docker compose -f docker-compose.yml -f docker-compose.test.yml up -d notification
docker compose run --rm --no-deps tests pytest -q tests/integration tests/unit --junitxml=/app/artifacts/integration.xml
docker compose run --rm --no-deps tests python -m scripts.export_schema
docker compose run --rm --no-deps tests python tests/load/benchmark.py --seconds 10 --users 4
docker compose run --rm --no-deps tests python tests/load/benchmark.py --scenario checkout --seconds 10 --users 4
docker compose run --rm --no-deps tests python tests/load/benchmark.py --scenario replay --seconds 10 --users 4
# Отдельные реальные аварии и stop/up (команда на Mac, не внутри контейнера):
python3 scripts/verify_resilience.py
# Вернуть обычный clock notification после тестов:
docker compose up -d notification
```

Тесты выполняют реальные HTTPS запросы, gRPC, SQL, Kafka, ES и Mongo. Flash-sale создаёт 100 разных покупателей, запускает 100 одновременных checkout и проверяет ровно 50 успехов/50 отказов при stock50. Fixtures используют уникальные данные; чужие БД и volumes не очищаются. Общий pytest намеренно пропускает два аварийных теста: они выполняются отдельной командой `verify_resilience.py`. Фактические результаты приведены в [журнале](docs/PROGRESS.md); XML и JSON сохраняются в игнорируемом `artifacts/public/`.

`verify_resilience.py` пересоздаёт только Order с одноразовыми fault flags, проверяет pytest, marker и увеличение настоящего Docker RestartCount, затем восстанавливает обычный Order. После этого останавливает свой Kafka, проверяет durable outbox и доставку после восстановления; затем выполняет stop/up всего своего проекта с проверкой семи БД, файлов KYC, Redis, ES, Mongo и mock bank. Тома не удаляются. Отдельный сценарий: `python3 scripts/verify_resilience.py --scenario saga` (также outbox/broker/persistence). Результаты — `resilience-all.json`, `outbox-verified.xml`, `saga-verified.xml`. Перед запуском соберите текущий код; runner монтирует последние scripts/tests, но не подменяет прикладной образ.

Benchmark использует по умолчанию 4 клиента, 10 секунд и паузу 0,1с между операциями. Параметры `--users`, `--seconds`, `--interval` позволяют менять нагрузку; `--output /app/artifacts/load-checkout.json` сохраняет JSON. Отдельно выводятся ошибки checkout и подготовки корзины; p95/p99 считаются по успешным измеренным запросам без времени подготовки корзины. Replay проверяет заголовок `X-Idempotency-Replay`. Эти короткие замеры не подтверждают NFR1 при 1000RPS или SLA.

## Диагностика и остановка

```sh
docker compose logs --tail=100 gateway order inventory payment
docker compose logs --tail=100 notification audit catalog
docker compose exec postgres psql -U postgres -d order_db -c '\dt'
docker compose exec -e KAFKA_HEAP_OPTS=-Xmx64m kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --list
docker compose exec -e KAFKA_HEAP_OPTS=-Xmx64m kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server kafka:9092 --list
docker compose exec redis redis-cli INFO persistence
docker compose exec redis-replica redis-cli INFO replication
docker compose exec elasticsearch curl -fsS http://localhost:9200/_cluster/health
docker compose exec mongo mongosh --quiet --eval 'db.adminCommand({ping:1})'
docker compose ps --all
docker system df
docker compose stop
# Возобновить без удаления данных:
docker compose up -d
```

Не удаляйте volumes для обычного перезапуска. При image download ошибках повторите `docker compose pull`; Elasticsearch закреплён на официальном Docker Hub, поскольку docker.elastic.co в текущей среде загружался медленно. Нет нужды менять глобальные Docker настройки или очищать чужие образы. `docker system df` только показывает использование диска. Если Docker сообщает resource exhaustion, посмотрите конкретный unhealthy сервис и его logs.

Секреты не выводятся через `docker compose config` без `--quiet` в публичные артефакты. Логи запросов не содержат Authorization/body; audit payload redacted. Не публикуйте `.srs1`, `.env`, certs/*.key и artifacts/private. Исходники СРС1 исключены также из Docker build context.

## Ограничения и Git

Локальный кластер не является3AZ, не доказывает RPO0/RTO<30s/SLA99.99%, autoscale/1000/5000RPS или PCI сертификацию. Проверенный необязательный профиль Catalog hot standby — `docker-compose.replica.yml`, команда испытания — `python3 scripts/verify_replica.py`. Основной профиль читает primary. Реализован проверяемый copy-only экспорт partitions старше года, но автоматический cold archive ClickHouse/S3 и WORM Object Lock3года требуют отдельного production внедрения. Команды реплики, экспорта и точный план production-приёмки — [архитектура и дополнительные профили](docs/ARCHITECTURE.md). Все отклонения перечислены в COMPLIANCE.

Исходный код опубликован в [https://github.com/notlowry/srs2-marketplace](https://github.com/notlowry/srs2-marketplace). Репозиторий публичный: просмотр README, скачивание ZIP и клонирование не требуют авторизации. Для уже скачанной копии откройте терминал в её корне и выполняйте инструкцию с `python3 scripts/setup.py`; повторное клонирование не нужно.

## Структура

```text
frontend/          React/TypeScript/Vite, локальные SVG, Nginx и Playwright
services/          Gateway, 9 сервисов/BFF и 3 внешних mock
shared/ proto/     транспорт, безопасность, события, protobuf
migrations/ infra/ SQL-версии, роли и инфраструктурные настройки
scripts/           setup, seed, проверки, архивирование и отчёт
tests/             integration, unit, load
docs/              матрица, архитектура, решения, схемы, исходник отчёта
artifacts/public/  генерируемые результаты локальных проверок (не Git)
certs/ .env        локальные секреты и сертификаты (не Git)
```

Первый запуск чистой копии не требует `.srs1/`, отчётов или архивов: проверяемая транскрипция модели включена в `docs/schema.json`. Приватные исходные материалы не публикуются. `scripts/report.py` создаёт DOCX по `docs/REPORT.md` при установленных изолированных зависимостях `python-docx` и `Pillow`; готовый комплект уже вынесен за пределы проекта.

## Финальная подготовка V2 (12.12.2026)

Главная страница открывает явно подписанную демовитрину: серверный attributes-фильтр `showcase=ryadom` выбирает8товаров. Переключатель «Открыть полный каталог» показывает все активные записи, включая исторические тестовые. Названия не используются для скрытия. Поиск, фильтры, total и пагинация рассчитываются существующим API. Для нового товара продавец может добавить характеристику `showcase=ryadom`, чтобы включить его в демовитрину. Обычные товары доступны в полном каталоге. Повтор seed сохраняет цены, изображения, UUID и остатки.

Магазины demo-продавцов называются «Рядом Техника» и «Дом и свет»; основной товар Quiet принадлежит merchant@demo.local. Все5demo-аккаунтов доступны. У pending@demo.local активна авторизация, но профиль продавца ожидает KYC.

Карточка товара повторно читает серверные рейтинг и отзывы каждые2секунды. Раньше однократный снимок агрегата мог устареть, пока Kafka уже публиковала новый отзыв. Локального вычисления рейтинга нет. Новые тесты ожидают серверные5,00/1 после отзыва и0 после hide.

Новые проверки V2: backend47passed/2skipped/46,62с; Playwright7/7/24,0с; без HTTP mocks. Два crash-теста не запускались. Chrome desktop/mobile проверены; Safari/Firefox не проверялись. Новый единый отчёт подготовлен отдельно от неизменённых оригиналов SRS2_SUBMISSION. GitHub не обновляется.

Единый академический отчёт V2 и полный комплект для Teams находятся в `../SRS2_FINAL_SUBMISSION_V2/`. Прежний `docs/REPORT.md` и документы `SRS2_SUBMISSION` сохранены как историческая backend-версия. Скрипт `scripts/report_v2.py` создаёт новый DOCX на основе прежнего Word-документа; экспорт PDF выполнен Microsoft Word. Большие документы и локальные доказательства не добавляются в Git.
