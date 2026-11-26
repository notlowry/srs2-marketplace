# ERD исходной модели и фактических баз

`auth.dbml`, `merchant.dbml`, `catalog.dbml`, `inventory.dbml`, `order.dbml`, `payment.dbml`, `audit.dbml` воспроизводят исходные поля и локальные связи СРС1. `logical.dbml` показывает логические межсервисные UUID-связи; они не являются физическими FK между БД.

Файлы `*-physical.dbml` получены из работающего PostgreSQL через системный каталог. Они включают технические таблицы, PK/unique/FK, CHECK, определения индексов и partition key. Дочерние месячные партиции опущены на схеме для читаемости. Полный машинный экспорт без содержимого таблиц находится в `artifacts/public/schema-actual.json`.

В Order/Audit физический PK состоит из `(id,created_at)`, глобальный UUID защищает registry. Ссылки позиций/истории идут в `order_registry`; составной FK и отложенный constraint trigger запрещают несовпадающее время и registry без строки. В исходных ERD сохранён концептуальный PK(id); эти файлы не выдаются за исполняемую PostgreSQL DDL. Обоснование — [DECISIONS](../DECISIONS.md).

Воспроизведение после запуска проекта:

```sh
docker compose run --rm --no-deps tests python -m scripts.export_schema
cp artifacts/public/*-physical.dbml docs/erd/
```

Ни исходный DOCX, ни приватные PNG, ни данные БД в эти экспорты не включаются. DBML можно открыть локальным просмотрщиком; не загружайте приватные исходники во внешние сервисы.
