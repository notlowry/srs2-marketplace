# Ход реализации СРС2

## Доведение локальной реализации — 2026-11-26, продолжение

Последний запрос: завершить реализацию по CODEX_TASK.md и повторно подготовить PDF с доказательствами только для владельца. Отдельный отчёт для преподавателя не готовить до новой команды. Этот раздел заменяет прежний список незавершённых локальных пунктов ниже.

- Завершены response DTO всех обязательных JSON routes, error schemas, MIME/attachment CSV/XLSX, OpenAPI тела подписанных bank/logistics callbacks. Общий API fixture проверяет фактические успешные JSON по Pydantic DTO. Callback structure валидируется после HMAC по raw body; подписанные некорректные тела возвращают422.
- Точечный реальный pytest: **4 passed,6.11s**, contracts.xml. Измерены create/search, update/search, review rating и hide rating от начала мутации до видимости через HTTP; все четыре <3s, первый прогон0.114–0.143s. Последующие результаты обновляют catalog-visibility.json.
- Добавлен и реально испытан docker-compose.replica.yml: PostgreSQL17.6 hot standby, read routing только display reads Catalog, проверка replay LSN и primary fallback при lag/outage. scripts/verify_replica.py прошёл: standby=true, UPDATE отвергнут, HTTP trace подтверждает replica route, настоящая остановка standby дала primary fallback за1.521s, после запуска standby=true. replica-summary.json. Первые старты не прошли из-за прав нового PGDATA и max_connections100<200 primary; startup исправлен (0700,200), повтор прошёл. Не заявляются3AZ/RPO0.
- Реализован copy-only экспорт старых месячных partitions scripts/archive.py с READ ONLY REPEATABLE READ, gzip JSONL, manifest/count/SHA256, запретом перезаписи. Для Order экспортируются также items/history. Hot данные не удаляются. Реальный test_archive.py: **1 passed,0.04s**, archive.xml; историческая fixture, экспорт, проверка сохранения источника, отказ повреждённого checksum. Это не S3/WORM; план deployment/retention/restore явно изложен в DEPLOYMENT.md, как допускает §7.
- Основной стенд пересобран; дополнительная standby остановлена с сохранением её тома. Основной профиль использует primary. Полный тест был преждевременно запущен во время compose up: **1 failed,29 passed,2 skipped,15 errors,1.45s** (Gateway ещё не был запущен, DNS name resolution); сохранён integration-before-readiness.xml. Этот запуск не считается успешным. Далее применяется явная проверка готовности до общего прогона.
- Повтор всех четырёх реальных аварийных сценариев текущей сборки завершён: **passed,187.68s**, resilience-all.json. Outbox ACK crash: **1 passed,6.36s**; Saga reserve→order crash: **1 passed,21.49s**, в обоих случаях marker и RestartCount0→1. Kafka stop/up: event опубликован и Audit получил его ровно один раз. Полный stop/up: сохранены семь SQL БД, KYC-файл, корзина/заказ/остатки/ledger/audit, Mongo, ES, Redis canary и mock bank. Runner учитывает только основной набор сервисов, поэтому сохранённые контейнеры дополнительной standby не мешают readiness.
- Итоговый общий реальный pytest после readiness: **45 passed,2 skipped,51.08s**, integration-review.xml (47cases,0failures/errors). Два skipped — отдельные успешные fault runs выше. Все успешные JSON дополнительно проверены по DTO. Flash-sale:100конкурентныхcheckout,50HTTP201/50HTTP409,oversell=false. Четыре измерения create/update/review/hide каталога: **0.1958/0.1294/0.1793/0.1150s**, deadline3s; catalog-visibility.json. Exporter в общем наборе повторно прошёл; архив содержит3исторические test fixtures, checksum corruption отвергнута, hot источник сохранён.
- `python3 scripts/reporting/collect.py --tests` заново собрал настоящий Docker/SQL/Kafka/Redis/ES/Mongo stdout и живой сценарий заказа; все команды exit0. Notification возвращён к обычным169s/86400s/10. Данные/тома других проектов не затрагивались. Лёгкий основной backend оставлен работающим:20long-lived процессов,19healthchecked healthy,maintenance running,migrate/seed Exited0; дополнительная standby остановлена без удаления тома.
- Подготовлен новый **PDF39страниц,23настоящих снимка,12таблиц**, тот же DOCX/HTML, страницы доказательств, manifest и quality-check. После улучшения читаемости выборки Audit PDF сократился с40до39страниц. Реальные JUnit/JSON/команды/OpenAPI/DBML и матрица скопированы в docs/review/evidence/. Это комплект для владельца, а не отдельный отчёт для преподавателя. Источники, секреты и JWT не публикуются. Инструменты воспроизведения: scripts/reporting/{collect,build,verify,package}.py и capture.mjs. ZIP для скачивания — artifacts/public/SRS2_REVIEW_PACKAGE.zip.
- Контроль PDF/DOCX прошёл:23embedded images,подписи1–23,нет пустых страниц/текста за краем,контрольные суммы исходных результатов совпадают; сканирование не нашло локальных секретов илиJWT. Повторно проверены AST всехPythonфайлов,совпадение7physicalDBMLсфактическимэкспортом иSHA256девяти техническихPNGсmediaDOCX. В папке исходных PNG также есть логотип; он исключается из числа девяти технических диаграмм и в отчёт не копируется.
- Обязательная локальная реализация и её проверки завершены. Честные разрешённые§7границы: S3 Object Lock, автоматическое расписание cold archive/eviction/restore и production3AZ/SLA/scaling/1000–5000RPS/PCI не реализованы/не доказаны; точный план — DEPLOYMENT.md. Матрица сохраняет productionNFRкак«частично». ПубличныйURLотсутствует, remote/push не выполнялись (§0.5 требует отдельного разрешения). LOCAL_ACCEPTANCE.md отделяет выполненный локальный объём от этих целей.

## Отчёт для проверки владельцем — 2026-11-26

Пользователь попросил проверить завершённость по регламенту и составить полный отчёт со скриншотами. Он явно подтвердил, что регламент — CODEX_TASK.md. При проверке не было заявления о100%закрытии всех пунктов.

- Подготовлен `docs/review/SRS2_REVIEW.docx` и `SRS2_REVIEW.pdf` (**37страницPDF,20встроенных изображений,11таблиц**); также HTML, PNG/SVG, страницы доказательств, manifest и quality-check.json. Это рабочая версия для владельца, не публикация.
- Свежий реальный pytest для отчёта: **43passed,2skipped,48.02s**, `artifacts/public/integration-review.xml`. Два opt-in fault tests показаны с результатами предыдущего реального прогона и его временем, а не выданы за новый запуск.
- Новый сценарий отчёта: orderc6edb252-d051-4495-8a77-9378085ae904, payment0c500b92-cfb3-4e24-a1ad-11b7594598b7. Зафиксированы pending/requires_action до3DS, затем paid→assembling→shipped→delivered, один charge, две проводки, отзыв. JWT/секреты в доказательства не выводились.
- Сняты настоящий Swagger и страницы с подлинным stdout/JSON: Docker/psql/pytest/Kafka/Redis/ES, Mongo retries503→200/max10, Audit Trace-ID/ACL, flash100/50, recovery и нагрузочные результаты. Изображения явно названы снимками страниц доказательств, не окнами Terminal/Docker Desktop. Семь ERD построены по актуальному системному каталогу PostgreSQL. Приватные PNG не копировались в отчёт.
- Повторная SHA256-сверка всех9техническихPNG с media оригинальногоDOCX прошла. Источники не изменялись.
- Выявлен и задокументирован остаток: у части REST-операций не детализированы response_model/схемы ответов и MIME экспорта в OpenAPI. Все35операций работают и request DTO проверены, однако полное описание ответов нельзя считать завершённым. Цель2–3s обновления каталога также не измерялась отдельно (функциональные ожидания10/30s).
- URL/remote отсутствует;3AZ/SLA/autoscale/PCI/read-replica/cold archive/WORM и целевые1000/5000RPS остаются открытыми. Отчёт содержит отдельный раздел12 с точными остатками и сверкой состава сдачи.
- DOCX/PDF проверены:20embedded images, последовательные подписи1–20, нет пустыхPDF-страниц и текста за краем, обязательные разделы и фактические числа присутствуют. Проверены текстPDF/XMLDOCX и потенциальныеGit-файлы: совпадений с локальными секретами/JWT нет. Исходные hashes результатов и файлов сохранены вmanifest/quality-check.
- Инструменты оформления находятся в `scripts/reporting/`; зависимости изолированы в `artifacts/private/report-venv`, профильChrome — в `artifacts/private/review/chrome-profile`. Личные браузерные профили, другие проекты и глобальные настройки не менялись. ChromePDF превысилтаймаут; итоговыйPDF собран локальнымReportLab из того же содержания, чтоDOCX. Форматы и изображения не отправлялись во внешние приложения.
- Notification возвращён на обычные169s/24h/10; финальныйCompose:20процессовrunning,19healthcheckshealthy,maintenanceбезhealthcheck,migrate/seedExited0. Бизнес-код не переписывался. Репозиторий не публиковался.

Воспроизведение отчёта и пояснение снимков — `docs/review/README.txt`. Текущий комплект предназначен для проверки владельцем; незакрытые пункты нельзя считать выполненными только по наличию отчёта.

## Текущее состояние — локальная реализация проверена, 2026-11-26

Пауза снята по прямому запросу пользователя. Работа продолжена с checkpoint, без переписывания работающих сервисов. Исправлены найденная гонка каталога и ошибка fixture лимитера, добавлены воспроизводимые испытания восстановления и фактические физические ERD.

- **Финальный pytest:43passed,2skipped,49.54s**, `artifacts/public/integration-final.xml`. Включены все35исходныхAPI,27исходныхтаблиц, изоляция семи БД, ACL дочерних audit partitions, pagination/TTL, ES/cache race и flash-sale100/50 (ровно50HTTP201/50HTTP409, oversell=false).
- Оба намеренно пропускаемых в обычном pytest fault tests прошли отдельно: outbox ACK1passed/6.23s и Saga1passed/21.32s. Проверены настоящие Docker RestartCount0→1 и markers. Kafka outage/recovery и полный stop/up persistence прошли. Итог всех4сценариев:185.24s, `resilience-all.json`.
- Последовательно измерены catalog/checkout/replay, по10s/4клиента: ошибок0. Checkout30.68RPS, p95=44.02ms,p99=91.77ms; replay35.20RPS,p99=22.41ms. Это результаты умеренной локальной нагрузки, не1000/5000RPS.
- Финальные `docker compose config --quiet` и **`docker compose up -d --build` без overrides** завершились успешно. Все20долгоживущих процессов running (19сhealthcheck — healthy, maintenance без healthcheck); migrate/seed Exited0. Проверено отсутствие fault flags Order. Notification восстановлен на169s/86400s/10attempts, ускорение0.025s отключено.
- Host `curl --cacert certs/dev.crt -fsS https://localhost:8443/health` вернул `{"status":"ok"}`. Swagger: https://localhost:8443/docs.
- Финальный `docker compose run --rm --no-deps tests python -m scripts.demo` прошёл на обычных настройках: order043cefaa-71da-4c04-a065-2cd213330a7b, payment94073125-8a74-4634-ac37-71d3bc57e53b, reviewf8a6d796-ca78-4624-b23e-c22f82777f52; история pending→paid→assembling→shipped→delivered.
- Обновлены README, REPORT, COMPLIANCE, REQUIREMENTS, DECISIONS и docs/erd. Семь `*-physical.dbml` получены из фактической БД; schema-actual.json не содержит данных. Исходники СРС1 не редактировались.
- Git локальный main, без commit/remote/push; новые файлы untracked и сохранены на диске. Финальная проверка секретов в101потенциальном Git-файле дала0совпадений. `.srs1`, `.env`, certs, artifacts исключены Git/build. Другие проекты и тома не изменялись.

Для повторного запуска: `docker compose up -d --build`. Для полного обычного pytest предварительно включить `docker-compose.test.yml` для Notification, как в README; после тестов вернуть base Compose. Отдельная проверка аварий: `python3 scripts/verify_resilience.py` на Mac. Краткое demo: `docker compose run --rm --no-deps tests python -m scripts.demo`.

Незавершённые production пункты перечислены в COMPLIANCE: Catalog read replica,3AZ sync replication/failover, cold archive/WORM, autoscale/SLA/PCI certification и количественная валидация1000/5000RPS. Локальный primary fallback и план архивирования документированы; эти механизмы не выдаются за реализованные или проверенные. URL удалённого репозитория и скриншоты владелец создаёт самостоятельно. Стенд сейчас оставлен запущенным с сохранёнными данными; остановка без удаления данных — `docker compose stop`.

Нижележащие разделы — история. Их незавершённые шаги и прежняя пауза заменены этим текущим состоянием.

## Возобновление — 2026-11-26

Пользователь разрешил продолжить с сохранённой точки. Повторно прочитаны AGENTS.md, CODEX_TASK.md и журнал; предыдущая пауза снята. Проверены локальные файлы и Docker: Engine28.3.3, Compose2.39.2, aarch64,8CPU,8218316800байт RAM. Все22контейнера проекта были остановлены; конфигурация `docker compose config --quiet` корректна. Начаты пересборка текущего workspace и запуск с явным test override времени webhook. Данные/тома не удаляются, другие проекты не затрагиваются.

Реальные прогоны после возобновления:

- `... tests pytest -q tests/integration tests/unit --junitxml=/app/artifacts/integration-resumed.xml`: **1 failed,40 passed,2 skipped,52.40s**. Ошибка fixture limiter: не определён второй JWT; исправлено явным повторным login своего пользователя.
- Повтор с bind-mount последнего tests: **1 failed,40 passed,2 skipped,71.40s**, `integration-resumed-fixed.xml`. Найдена гонка: consumer инвалидировал cache до ES refresh и SQL commit рейтинга. Пустая/устаревшая выдача могла сохраниться на60s. Исправление: bulk indexing с одним refresh на пакет, смена generation после SQL commit; post-commit hook повторяется и при inbox replay. Добавлена реальная проверка заранее закэшированного пустого поиска.
- Persistence probe расширен: уникальный merchant с KYC, customer/address/cart, оплаченный заказ/ledger, остатки, audit, Mongo delivery, ES, Redis canary и mock bank. После настоящего stop/up он проверит все эти данные, а не только чтение заказа.

Подтверждённые результаты исправления и восстановления:

- Полный pytest `integration-catalog-fixed.xml`: **42 passed,2 skipped,51.51s**, включая новую регрессию пустого поиска. Flash-sale100/50:50HTTP201/50HTTP409, oversell=false.
- `python3 scripts/verify_resilience.py`: **все4сценария прошли,185.24s**, `artifacts/public/resilience-all.json`. Outbox ACK crash:1passed/6.23s, Order RestartCount0→1 и marker; Saga reserve→order crash:1passed/21.32s, RestartCount0→1 и marker. Обычная конфигурация Order восстановлена.
- Kafka реально остановлен; Gateway создал заказ, outbox оставался unpublished. После запуска broker событие опубликовано и Audit получил его ровно один раз.
- Реальный stop/up всех22контейнеров без удаления томов: подтверждены user/address, активный merchant/KYC-файл, Catalog/ES, корзина и оплаченный заказ, stock/reserved, encrypted payment/ledger, audit, Mongo delivery history, Redis canary и mock bank. Вспомогательный probe не хранит JWT/секреты.
- Первая попытка runner остановилась до fault tests из-за поведения Compose `up --wait` с seed Exited0; readiness исправлен на проверку actual states/health/exit codes. Этот ранний запуск не считается успехом.
- Фактический экспорт семи БД обновлён через `scripts.export_schema` и скопирован в `docs/erd/*-physical.dbml`; включает PK/unique/FK, CHECK, SQL indexes и partition keys. Данные/секреты не экспортируются.
- Проверка Python AST54файлов прошла. Проверка100потенциальных Git-файлов не нашла совпадений с локальными секретами; `.srs1`, `.env`, certs и artifacts игнорируются. Tracked файлов0, remote отсутствует.

Умеренные измерения (последовательные запуски на том же Docker ARM64/8CPU/7.65GiB,4клиента,10s,пауза0.1s; подготовка корзины не входит в latency):

| Сценарий | Запросов | Время,s | RPS | Ошибок | p95,ms | p99,ms |
|---|---|---|---|---|---|---|
| Каталог |348|10.06|34.58|0|18.85|207.93|
| Checkout |310|10.11|30.68|0|44.02|91.77|
| Cache replay checkout |356|10.11|35.20|0|19.38|22.41|

Команда: `docker compose run --rm --no-deps -v ./tests:/app/tests:ro tests python tests/load/benchmark.py --scenario checkout --seconds 10 --users 4 --output /app/artifacts/load-checkout.json`; для остальных scenario=catalog/replay. JSON — `load-{catalog,checkout,replay}.json`. Preparation errors0 во всех трёх запусках. Это не нагрузка1000/5000RPS и не доказательство production NFR.

Финальная пересборка/регрессия, проверка дочерних audit partitions, возврат обычного времени Notification и синхронизация итоговых документов завершены; результаты приведены в текущем состоянии выше. Более ранние записи ниже относятся к предыдущей сессии.

## ПАУЗА ПО ПРОСЬБЕ ПОЛЬЗОВАТЕЛЯ — 2026-11-26

Работа остановлена по сообщению «стоп, продолжим ровно с этого момента когда вернусь домой». Продолжать реализацию и запускать новые проверки только после возвращения пользователя. Все файлы сохранены локально; Docker Compose проекта остановлен без удаления контейнеров, образов и томов. Другие проекты не затрагивались.

### Подтверждённые результаты к моменту остановки

- Последний полный реальный прогон: **41 passed, 2 skipped, 80.96s**, `artifacts/public/integration.xml`. Два пропуска — отдельные opt-in испытания аварийного завершения, а не успешные проверки.
- Команда полного прогона: `docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm --no-deps -v ./tests:/app/tests:ro tests pytest -q tests/integration tests/unit --junitxml=/app/artifacts/integration.xml`.
- Flash-sale: 100 конкурентных checkout, остаток 50; **50 HTTP201 и 50 HTTP409**, oversell отсутствует. Свидетельство — `artifacts/public/flash-summary.json` и общий XML.
- Проверены все 35 исходных API-операций, схема/изоляция ролей/партиции, компенсации, платежи, webhook retries и остальные сценарии общего набора. Исправлены перегрузка healthchecks, polling SKU lock, starvation SQL pool и задержка ES индексации; Elasticsearch теперь использует асинхронный refresh.
- Начатый до просьбы остановиться отдельный crash-after-Kafka-ACK прогон завершился: **1 passed, 6.30s**, `artifacts/public/crash.xml` (JUnit: 0 failures/errors/skipped). После остановки новые тесты не запускались.
- Команда отдельного испытания: `docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm --no-deps -e RUN_CRASH_TEST=1 tests pytest -q tests/integration/test_crash.py --junitxml=/app/artifacts/crash.xml`; перед этим Gateway и Order подняты с `docker-compose.crash-test.yml`.

### Точная точка продолжения

1. Прочитать этот checkpoint, AGENTS.md и CODEX_TASK.md. Не начинать проект заново. Исходники `.srs1/` не изменялись.
2. Последний полный зелёный прогон предшествует последним изменениям: limiter Gateway теперь привязан к устойчивому actor/IP вместо сырого JWT; обновлён limiter test; добавлены проверки pagination/TTL в `test_api.py`; добавлен selector типа события для crash-after-ACK. Эти изменения требуют нового полного прогона. Отдельный ACK crash уже прошёл, но не заменяет регрессию всего набора.
3. Контейнеры Gateway/Order перед остановкой использовали последнюю сборку и override crash-after-ACK; остальные сервисы — предыдущие совместимые сборки. `scripts/broker_probe.py` и последние API assertions появились после сборки образа: пересобрать app перед запуском, либо явно bind-mount scripts/tests. Нельзя считать текущий image тождественным всему последнему workspace.
4. Для общего запуска после возвращения: `docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --build`, затем полный pytest командой выше. Это удалит crash override из конфигурации Order. Если повторять ACK fault test, пересоздать Order: одноразовый marker `/tmp/outbox-crashed` мог сохраниться в его writable layer. В обычном запуске fault flags должны отсутствовать.
5. Выполнить ещё не запущенный Saga crash-after-reservation тест с `docker-compose.saga-test.yml` и `RUN_SAGA_CRASH_TEST=1`; затем восстановить обычный Order. Реальный broker outage/recovery (`scripts.broker_probe write/verify` со stop/up только своего Kafka), stop/up persistence (`scripts.persistence_probe write/verify`) и умеренный benchmark также **ещё не запускались**.
6. Обновить фактический экспорт схемы, перенести physical DBML в `docs/erd`, закончить сверку матрицы/COMPLIANCE/REPORT по результатам. Фактический экспорт уже имеется в игнорируемом `artifacts/public/`.
7. Финальные config/build/up/ps и проверка приватности Git. Git локальный, ветка main; коммитов и remote нет, файлы пока untracked. `.env`, certs, `.srs1/` и artifacts исключены; никаких push/публикаций не выполнялось. Секреты и содержимое приватных исходников не выводить.

Production цели SLA/1000–5000RPS/p95/p99, 3AZ/RPO/RTO, PCI certification, Catalog read replica, cold archive/WORM остаются открытыми. Сохранённые результаты не означают полного завершения ТЗ. Нижележащие записи — история; их старые «следующие шаги» заменены этим checkpoint.

## 2026-11-26 — исходное состояние

- Полностью прочитаны AGENTS.md, CODEX_TASK.md и `.srs1/source-text.txt`; DOCX разобран как ZIP/XML, включая таблицы NFR и формулы. Просмотрены все девять PNG. SHA-256 каждого PNG совпадает с соответствующим `word/media/image*.png` оригинала. Исходники не изменялись.
- Workspace содержит только исходники и задание, Git пока не инициализирован.
- Проверено: macOS ARM64; системный Python 3.9.6 (приложение будет работать в Python 3.12 контейнере); Docker Compose v2.39.2; Docker Engine 28.3.3, aarch64, 8 CPU, 7.654 GiB. Доступ к Docker предоставлен штатным разрешением. Порт 8443 свободен.
- Обнаруженные конфликты: глобальный PK UUID против месячного partition key; Token Bucket против Sliding Window. Решения будут отражены в DECISIONS.md и физической DDL.
- Начата проверка manifests фиксированных версий образов. Интеграционные тесты ещё НЕ ЗАПУСКАЛИСЬ.

## Следующие этапы

1. Матрица требований и исходная схема, Compose, миграции, инфраструктура.
2. gRPC процессы, Gateway, доменная логика и устойчивые фоновые обработчики.
3. Реальный запуск, интеграционные проверки, исправления, отчёт.

## Выполненная реализация и реальные проверки

- Созданы 13 прикладных/внешних процессов: Gateway, Auth, Merchant, Catalog, Order, Inventory, Payment, Notification, Audit, Admin BFF, mock bank/CRM/logistics. Есть реальные gRPC/protobuf, PostgreSQL, Redis+replica/AOF, Kafka KRaft, ES, Mongo; outbox/inbox, recovery, 3DS/HMAC, ledger/payout, модерация, KYC multipart, delivery callback, rating/search, audit ACL, TLS и два limiter.
- Миграции реально выполнены для 7 БД. Версионированная SQL DDL с checksum; app/migrator роли изолированы. Фактический экспорт `artifacts/public/schema-actual.json` и 7 physical DBML создан через `scripts.export_schema`.
- Проверены manifests Python3.12.12, PostgreSQL17.6, Redis7.4.5, Kafka3.9.1, Mongo8.0.13, ES8.17.10, все ARM64. Vendor Elastic registry загружался медленно; официальный Docker Hub image той же версии проверен и загружен, digest закреплён. Другие проекты не изменялись.
- `docker compose config --quiet` — PASS. `docker compose up -d --build` — выполнен, реальные infra/app healthchecks и seed прошли. Единственный host port — loopback8443. Для Docker Desktop Gateway добавлена edge bridge network поверх internal private network; без неё .NetworkSettings.Ports был пуст.
- `docker compose run --rm --no-deps tests pytest -q tests/integration/test_schema.py tests/unit --junitxml=/app/artifacts/schema-unit.xml` — **26 passed, 10.31s**. До исправления introspection query было 6 failed/20 passed: runtime не видит все FK в information_schema; pg_constraint подтверждает фактические FK, без расширения runtime прав.
- Первый `test_api.py -x` — **4 passed, 1 failed, 130.41s**. В числе прошедших — полный положительный сценарий всех 35 операций, безопасность и concurrent idempotency/payment. Ошибка была в подготовке 100 покупателей (503 параллельного login). Argon2 ограничен 4 слотами и вынесен из SQL transaction, fixture подготовка ограничена 4 потоками; собственно checkout остаётся 100 конкурентных потоков/barrier.
- `tests/integration/test_failures.py -x` — **6 passed, 100.67s**: TLS1.3-only, webhook503→200 и10attempts в Mongo, оба limiter, concurrent payout и failed reversal, bank circuit breaker delay/fail/recover, archived/blocked checkout.
- Демонстрация `scripts.demo` — PASS: order59789161-3921-44e4-bddf-8cf81bafcaf7 прошёл pending→paid→assembling→shipped→delivered, создан review. PAN/CVV не использовались.
- Host `curl --cacert certs/dev.crt -sS https://localhost:8443/health` — `{status:ok}`. Встроенный curl автоматически согласует TLS1.3, но принудительный --tlsv1.3 возвращает exit4; README исправлен. Реальный TLS version/отказ TLS1.2 подтверждён integration test.
- Повтор flash-sale после исправления login: **1 failed, 53.20s**, HTTP201=47,409=40,503=13. В PostgreSQL stock50/reserved50/available0, oversell не обнаружен, но тест НЕ ПРОЙДЕН из-за таймаутов. Внесены per-process SKU lock перед Redis-lock (против polling storm), Gateway/gRPC pools128 и MALLOC_ARENA_MAX2. Новый образ собран, выполняется обновление контейнеров `-f docker-compose.yml -f docker-compose.test.yml up -d`.
- Одно промежуточное API cache assertion было нестабильно: асинхронная инвалидизация между двумя GET допустима, тест теперь дожидается настоящего cache hit. Проверка не заменена статикой.

## Текущее продолжение

1. Дождаться завершения текущего Compose up; снова выполнить flash-sale100/50 без снижения конкуренции, debug при ошибках.
2. Полный pytest через настоящий Gateway, затем crash-after-ACK, broker outage/recovery, stop/up persistence, умеренный benchmark. Все результаты записывать точно; пока crash и load НЕ ЗАПУСКАЛИСЬ.
3. Применить последнюю миграционную ACL для дочерних order partitions, экспортировать physical schema в docs/erd. Завершить COMPLIANCE и обновить матрицу/REPORT фактическими результатами.
4. Финальный config/build/up/ps, Git/local privacy scan. Публичного remote нет, публикация не разрешалась.

Production пункты остаются открытыми: 3AZ/RPO/RTO/SLA/autoscale/PCI certification, local Catalog read replica, автоматический cold archive/WORM. Это не результаты локальных тестов. Исходный capacity planning сохранён в docs/CAPACITY.md.
