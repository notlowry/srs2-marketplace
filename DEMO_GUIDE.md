# Как запустить и показать СРС2

Все аккаунты и банковские данные ниже учебные. Вводить настоящие карты или документы не нужно.

## 1 Открыть проект и запустить

Открой Docker Desktop через Applications. Дождись надписи о запущенном Engine. В VS Code выбери File → Open Folder → `/Users/lowry/Downloads/marketplace-starter`, затем Terminal → New Terminal. Выполни:

```sh
cd /Users/lowry/Downloads/marketplace-starter
python3 scripts/setup.py
docker compose up -d --build
docker compose ps --all
docker compose logs migrate seed
curl --cacert certs/dev.crt https://localhost:8443/health
```

У migrate и seed должно быть Exited(0), у остальных основных контейнеров — running; у контейнеров с healthcheck — healthy. Maintenance работает без healthcheck. Если gateway ещё запускается, снова выполни `docker compose ps --all`, затем curl. Успешный ответ — `{"status":"ok"}`. Два остановленных контейнера postgres-replica/replica-init относятся к необязательному профилю, запуску не мешают. Ничего не удаляй.

## 2 Swagger и вход

Открой https://localhost:8443/docs. Браузер предупреждает о self-signed сертификате: для этого локального адреса выбери расширенные настройки и переход на localhost. Сертификат создаётся твоим setup; отключать HTTPS в проекте не нужно.

Пароль всех demo-аккаунтов: `Demo-Password-2026!`.

| Email | Роль |
|---|---|
| customer@demo.local | Покупатель |
| merchant@demo.local | Активный продавец |
| merchant2@demo.local | Второй продавец |
| pending@demo.local | Продавец, ожидающий KYC |
| admin@demo.local | Администратор |

В Swagger раскрой POST `/v1/auth/login`, нажми Try it out. Введи email покупателя и пароль, затем Execute. Из ответа скопируй только значение `access_token`, без кавычек. Нажми Authorize сверху, вставь токен без слова Bearer, затем Authorize и Close. Сам токен не показывай на скриншотах. Для смены роли нажми Authorize → Logout, получи другой токен через login и авторизуйся заново.

## 3 Создать товар с остатком

Войди как `merchant@demo.local`. POST `/v1/products`:

```json
{"title":"Товар для защиты","description":"Учебный пример","category_id":1,"price":"15000.00","images":["https://example.invalid/demo.png"],"attributes":{"color":"black"}}
```

Ответ201 содержит `id`. Скопируй его как PRODUCT_ID. В PUT `/v1/merchant/inventory/{product_id}` вставь этот id и тело `{"stock_quantity":5}`. Ответ200 подтверждает остаток. GET `/v1/merchant/orders` показывает только заказы текущего продавца. Изображение — учебный URL, его загрузка не требуется для работы API.

## 4 Поиск и корзина

Войди покупателем. GET `/v1/products`: можно задать q=`Товар для защиты`, category_id=1, min_price=100, max_price=20000, min_rating=0, attributes=`{"color":"black"}`, limit=20 и offset=0. Поиск обновляется асинхронно, обычно менее3с. PRODUCT_ID также можно получить из этой выдачи; используй товар, созданный на предыдущем шаге.

POST `/v1/users/me/addresses` с телом `{"city":"Алматы","street":"Учебная","house":"1"}` возвращает id адреса. Сохрани его как ADDRESS_ID. GET того же пути показывает уже сохранённые адреса.

GET `/v1/cart` покажет текущую корзину. Если в ней старые позиции, скопируй их id и удали через DELETE `/v1/cart/items/{id}`, чтобы демонстрационный заказ содержал выбранный товар. POST `/v1/cart/items`:

```json
{"product_id":"PRODUCT_ID","quantity":1}
```

Замени PRODUCT_ID реальным UUID из ответа. Для изменения количества PATCH `/v1/cart/items/{id}` принимает `{"quantity":2}`; id позиции бери из GET cart, это не id товара. Для покупки оставь1шт.

## 5 Checkout и 3DS

POST `/v1/orders`: в заголовок Idempotency-Key введи новый уникальный текст, например `defense-order-20261127-1`. При новой покупке используй другой ключ. Тело:

```json
{"delivery_method":"courier","address_id":"ADDRESS_ID"}
```

ADDRESS_ID замени своим адресом. Ответ201 содержит id заказа (ORDER_ID), статус pending, сумму и items. Цену и сумму клиент не задаёт. Заказ резервирует товар на900с: не откладывай оплату.

POST `/v1/payments/intents`: Idempotency-Key=`defense-payment-20261127-1`, тело `{"order_id":"ORDER_ID"}`. Ответ содержит payment id, requires_action и challenge_url. Пока подтверждения нет, списания нет.

Раскрой дополнительный POST `/v1/mock-bank/challenges/{id}/confirm`. В id вставь **payment id**, тело `{"method":"mock_tok_success"}`. Альтернативная оплата — `mock_alt_success`, отказ — `mock_tok_fail`. Execute выполняет настоящий HTTP-вызов учебного банка и подписанный callback. Карточных реквизитов нет. GET `/v1/orders/{id}` с ORDER_ID спустя короткое время покажет paid. Повтор неизменённого intent с тем же ключом безопасен; другой запрос с тем же ключом даёт409.

## 6 Сборка, доставка и отзыв

Смени роль на продавца. GET `/v1/merchant/orders` покажет оплаченные позиции. POST `/v1/merchant/orders/{id}/confirm` с ORDER_ID подтверждает сборку. POST `/v1/merchant/orders/{id}/dispatch` возвращает shipment_id. Дополнительный POST `/v1/mock-logistics/{id}/deliver` принимает **shipment_id** и вызывает подписанное уведомление доставки.

Снова войди покупателем. GET `/v1/orders/{id}` покажет delivered и history: pending → paid → assembling → shipped → delivered. Скопируй id купленной позиции из items как ORDER_ITEM_ID. POST `/v1/reviews`:

```json
{"product_id":"PRODUCT_ID","order_item_id":"ORDER_ITEM_ID","rating":5,"comment":"Покупка завершена"}
```

Отзыв разрешён только на свою доставленную позицию, один раз. GET `/v1/orders` показывает историю покупок. Продавец может посмотреть `/v1/merchant/transactions`, экспортировать через `/v1/merchant/transactions/export?format=csv` или xlsx. Для вывода нужен положительный доступный баланс: POST `/v1/merchant/payouts`, новый Idempotency-Key, тело `{"amount":"100.00","iban":"DEMO-KZ-12345678"}`. Не используй настоящий IBAN.

## 7 Администратор

Войди admin. GET `/v1/admin/merchants?status=pending` показывает очередь; merchant id бери из ответа. Документы загружаются продавцом через multipart POST `/v1/merchant/documents`, поля doc_type и file; используй только синтетический PDF/PNG до2MiB. Администратор получает защищённый file_url и может одобрить `/v1/admin/merchants/{id}/approve`.

PATCH `/v1/admin/products/{id}/block` принимает `{"reason":"Учебная модерация"}`. PATCH `/v1/admin/categories/{id}/commission` — `{"commission_rate":"12.00"}`, id=1. PATCH `/v1/admin/reviews/{id}/hide` скрывает отзыв. GET `/v1/admin/fraud-alerts` возвращает alerts; PATCH `/v1/admin/fraud-alerts/{id}` с `{"status":"blocked"}` реально блокирует незавершённый платёж и освобождает резерв. PATCH `/v1/admin/users/{id}/block` с reason блокирует пользователя, включая ранее выданные JWT. Не блокируй demo-admin или demo-продавца перед показом остальных функций. Изменения сохраняются.

## 8 Автоматическая демонстрация и тесты

Если не хочется вручную копировать UUID, готовый сценарий сам создаёт товар, адрес, заказ, оплачивает, доставляет и публикует отзыв:

```sh
docker compose run --rm --no-deps tests python -m scripts.demo
```

Он печатает фактические UUID и историю заказа, не токены. Корзина demo-покупателя должна содержать только действующие товары. Проверки:

```sh
docker compose -f docker-compose.yml -f docker-compose.test.yml up -d notification
docker compose run --rm --no-deps tests pytest -q tests/integration tests/unit --junitxml=/app/artifacts/integration.xml
docker compose up -d notification
```

Test override ускоряет только время повторов вебхука, после проверки возвращаются обычные параметры. Последняя зафиксированная проверка:46passed,2skipped. Два crash-теста запускаются отдельно командой `python3 scripts/verify_resilience.py`: она останавливает только контейнеры этого проекта и возвращает их, тома сохраняет. Во время такой проверки стенд кратковременно недоступен.

## 9 Посмотреть компоненты

```sh
docker compose exec postgres psql -U postgres -d auth_db -c '\dt'
docker compose exec postgres psql -U postgres -d order_db -c '\dt'
docker compose exec postgres psql -U postgres -d payment_db -c 'SELECT id,status,amount,currency FROM payments ORDER BY created_at DESC LIMIT 5'
docker compose exec -e KAFKA_HEAP_OPTS=-Xmx64m kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --list
docker compose exec -e KAFKA_HEAP_OPTS=-Xmx64m kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server kafka:9092 --list
docker compose exec redis redis-cli INFO persistence
docker compose exec redis-replica redis-cli INFO replication
docker compose exec elasticsearch curl -fsS http://localhost:9200/_cluster/health
docker compose exec mongo mongosh --quiet --eval 'db.adminCommand({ping:1})'
docker compose logs --tail=50 order payment inventory notification
```

Не показывай `.env`, JWT, закрытые ключи и полный вывод конфигурации с секретами. Для сообщения об ошибке достаточно имени сервиса, HTTP-кода и Trace-ID.

## 10 Остановить и вернуться позже

```sh
docker compose stop
# После возвращения запусти Docker Desktop и выполни:
docker compose up -d
docker compose ps --all
```

Не используй `down -v`, удаление volumes или глобальную очистку Docker. Для конфликта порта поменяй GATEWAY_PORT в своём `.env`, перезапусти gateway и используй новый порт вместо8443. Если сервис unhealthy, смотри `docker compose logs --tail=100 ИМЯ_СЕРВИСА`. Команда `docker compose up -d --build` нужна после изменения исходного кода.
