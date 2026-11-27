# Состояние СРС2 —27.11.2026

Пользователь разрешил весь финальный этап из приложения и очистку, включая академический отчёт. Продолжено существующее решение, архитектура и исходные документы не переписывались. Предыдущие подробные журналы и SRS2_REVIEW сохранены во внешнем архиве.

## Фактически завершено

- Сверены исходный СРС1,9диаграмм,15FR,35API,27исходных таблиц и7NFR с кодом/миграциями/тестами. Все обязательные локальные функции реализованы. Сохраняются отдельные Gateway и9сервисов/BFF, реальные7PGБД/gRPC/Kafka/Redis/ES/Mongo и3mock.
- Найден реальный дефект admin-block: ранее менялся только status. Исправлено в Payment минимально: challenge409, outbox payment.failed в том же commit, освобождение резерва Order; поздний success банка→идемпотентный refund, blocked сохраняется, ledger не создаётся. Регрессия: `tests/integration/test_admin_block.py` через реальные Gateway/банк/SQL.
- Дополнены проверки min_rating после review/hide и callback альтернативной оплаты. Целевой прогон сначала1failed/2passed из-за общей категории fixture; исправлена изоляция нового теста. Повтор3passed/4,33с. Оба XML сохранены в архиве; неуспешный прогон не считается успешным.
- `docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --build` прошёл. После readiness общий pytest: **46passed,2skipped,52,82с**,48cases/0failures/0errors, `artifacts/public/integration-final.xml`. Два пропуска — отдельные opt-in crash tests.
- `python3 scripts/verify_resilience.py`: все4реальных сценария **passed,187,13с**. Outbox ACK и Saga reserve→order действительно увеличили Docker RestartCount0→1; Kafka действительно остановлена/восстановлена; полный stop/up сохранил7БД,KYC,cart/order/ledger/audit,Mongo,ES,Redis иmock bank. `resilience-all.json`, `outbox-verified.xml`, `saga-verified.xml`.
- Flash100параллельных покупателей,stock50:50HTTP201/50HTTP409,oversell=false. Catalog create/update/review/hide:0,1822/0,1824/0,2264/0,1188с при deadline3с. HTTPS/Swagger/OpenAPI,roles/Kafka/stores проверены настоящими командами.
- На обычных настройках `docker compose run --rm --no-deps tests python -m scripts.demo` дал delivered, история pending→paid→assembling→shipped→delivered. Доказательство `demo-final.json`; JWT не выводился. Notification восстановлен169с/86400с/10, fault flags отключены.
- Прежние измерения26.11: catalog34,58RPS p95=18,85/p99=207,93мс; checkout30,68RPS44,02/91,77мс; replay35,20RPS19,38/22,41мс,0ошибок,4клиента/10с/interval0,1. Это не1000/5000RPS.
- Сохранены ранее реально проверенные optional PG standby/LSN routing/primary fallback1,521с и copy-only exporter старых partitions с checksum/integrity test. Основной профиль читает primary. Ни3AZ,ниS3WORM не заявляются реализованными.
- Добавлены HLD и общая логическая ERD,7схем с полями/PK/FK и registry. SVG редактируемые, PNG используются в Word. Полные дополнительные таблицы и ключи — в7physicalDBML, исходные27таблиц — docs/schema.json.
- Академический DOCX и PDF созданы через Microsoft Word16.115.2:38страниц,13изображений,9реальных таблиц; первая страница пустая, автоматическое заполненное оглавление, A4/TNR14/single/30-10-20-25мм, номера снизу от введения. Все страницы PDF просмотрены, исправлены ширины таблиц и одинокая строка. Личные метаданные удалены, секреты/JWT отсутствуют. Источник — docs/REPORT.md, generator — scripts/report.py.
- ARCHITECTURE объединяет прежние CAPACITY/DEPLOYMENT. README/DEMO_GUIDE/COMPLIANCE/REQUIREMENTS/DECISIONS актуализированы. Старые документы и инструменты оформления сохраняются в архиве; файлы запуска/миграции/тесты/env/certs/volumes не удаляются.

## Архив, сдача и следующая проверка

Внешний архив: `/Users/lowry/Downloads/SRS2_ARCHIVE/`. Исходный checkpoint `2026-11-27_010348_before_final/previous-materials.zip` содержит199файлов с провереннымиSHA256. Дополнительный snapshot финального этапа сохраняет новые доказательства до очистки. Приватный исходный СРС1 переносится в reference/.srs1 с проверкой hashes и доступен по скрытой ссылке .srs1; он не попадает в Git/build.

Финальный комплект: `/Users/lowry/Downloads/SRS2_SUBMISSION/`: DOCX,PDF,COMPLIANCE.md,GITHUB_LINK.txt. GitHub remote отсутствует, gh не установлен, публикация не разрешена. РеальныйURL не выдумывается; в отчёте один явно обозначенный заполнитель. Перед сдачей нужны титул пользователя и согласованная публикация/доступ преподавателю.

Очистка завершена. Сохранены230файлов финального этапа в `2026-11-27_final_stage/materials.zip`, ZIP и каждыйSHA256 проверены до удаления. Исходные12файлов СРС1 побайтово сверены с reference/.srs1. Устаревшие отчёты/документы/концептуальные дубли DBML и инструменты прежнего оформления убраны из активного дерева; приватная .srs1 — игнорируемая ссылка. В docs остались6основных документов, транскрипция, физические DBML и только используемые изображения.

После очистки `docker compose config --quiet` и повторный build/up прошли. Readiness всех22основных сервисов подтверждена. Полный pytest повторно: **46passed,2skipped,46,46с**, `artifacts/public/integration-clean.xml`. Предыдущий отчётный XML52,82с сохранён отдельно без подмены. AST61Python-файла и ссылки Markdown проверены. Финальный локальный commit подготовлен после этих проверок; remote/push не выполнялись. Сквозная демонстрация после очистки также завершилась delivered (demo-clean.json). Обычные настройки Notification169с/86400с/10 и отсутствие обеих действительных fault flags проверены.

## Границы

Все15FR/35API/27таблиц проверены локально. Production1000/5000RPS,SLA99,99%,CPU<70%,sync3AZ/RPO0/RTO<30с,PCIcertification,S3ObjectLock и автоматическое cold eviction/restore остаются неподтверждёнными/неразвёрнутыми; план в ARCHITECTURE. Запускать30productionсерверов наMac не требуется. ПубликацияGitHub — отдельное разрешение пользователя. Ничего из соседних проектов/томов не изменялось.
