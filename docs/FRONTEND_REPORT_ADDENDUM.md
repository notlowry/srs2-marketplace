# Дополнение к академическому отчёту: веб-интерфейс

Дата: 12.12.2026. Исходные docs/REPORT.md и финальные DOCX/PDF не изменяются. Этот документ описывает расширение для последующего согласования; он не заменяет академический отчёт.

## Изменения, предлагаемые для отчёта

1. Добавить клиентский слой: React, TypeScript, Vite и React Router, раздельные маршруты покупателя, продавца и администратора. Дизайн «Рядом» — локальное учебное оформление.
2. Дополнить топологию внутренним контейнером frontend (Nginx, 64 МиБ). Единственная внешняя точка остаётся Gateway, https://localhost:8443/. Swagger сохраняется на /docs. Новых БД, публичных портов и межсервисных SQL нет.
3. Добавить десять GET-операций чтения для UI, отдельно от исходных 35. Полная таблица и проверки прав — docs/DECISIONS.md, tests/integration/test_frontend_reads.py.
4. Описать клиентские меры: роль и guards, refresh rotation, обработка HTTP/Trace-ID, устойчивые Idempotency-Key, блокировка повторных отправок, BigInt для денежных сумм, обновление статуса заказа.
5. Указать добавочный идемпотентный scripts/seed_frontend.py: восемь товаров двух существующих продавцов, две категории, локальные SVG, сохранение имеющихся остатков и цен. Это настоящие записи через Gateway, а не frontend mocks.
6. Дополнить тестирование реальными сценариями Playwright в Chrome на 1440×900 и 390×844; число успешных проверок приводить из фактического XML/журнала после выполнения. Результаты этого этапа — docs/PROGRESS.md.

## Рекомендуемые скриншоты

Настоящие браузерные снимки сохраняются в artifacts/public/frontend/screenshots/ (локально, игнорируются Git):

- 01-catalog-desktop.png — витрина на ноутбуке;
- 02-catalog-mobile.png — адаптивный экран;
- 03-seller-products.png — каталог продавца;
- 04-checkout.png — оформление с адресом;
- 05-test-3ds.png — отдельное подтверждение тестового банка;
- 06-paid-order.png — оплаченный заказ;
- 07-seller-orders.png — сборка и отгрузка;
- 08-finance.png — реестр и доступный баланс;
- 09-product-review.png — отзыв после доставки;
- 10-admin-reviews.png — модерация отзывов;
- 11-admin-fraud.png — решение по антифрод-сигналу.

Скриншоты считаются доказательством только после фактического успешного прогона. Ограничения backend по production NFR сохраняются; добавление UI их не подтверждает. Новая публикация GitHub не разрешена этим заданием и не выполняется.

## Фактические результаты приёмки

12.12.2026: Playwright **7/7 за23,7с**, Chrome158; backend **47passed,2skipped за46,63с**. TypeScript/Vite, npm audit(0), Compose build/up, ARM64, HTTPS/Swagger, разбор скачанных CSV/XLSX и повтор seed прошли. Сохранены исходные184товара/995заказов/1338пользователей; новые тестовые fixtures отделены, записи не удалены. Нормальные параметры уведомлений возвращены. Все11PNG выше сняты настоящим Chrome. Непрошедшие первые6попыток сохранены отдельно; причины и исправления перечислены в PROGRESS.

Условия и границы проверки: Chrome1440×900 и390×844, без HTTP mocks. Отдельные crash-тесты и нагрузка1000/5000RPS повторно не выполнялись. Safari/Firefox и принудительные сетевые обрывы не проверялись. Server logout и edit/delete адресов отсутствуют в исходном API. Frontend расширение остаётся в локальной ветке frontend/marketplace-ui, публикация не выполнялась.

## Изменённые и новые файлы

- `.dockerignore`
- `.gitignore`
- `DEMO_GUIDE.md`
- `Dockerfile`
- `README.md`
- `docker-compose.yml`
- `docs/ARCHITECTURE.md`
- `docs/DECISIONS.md`
- `docs/FRONTEND_REPORT_ADDENDUM.md`
- `docs/PROGRESS.md`
- `docs/REQUIREMENTS.md`
- `frontend/.dockerignore`
- `frontend/Dockerfile`
- `frontend/index.html`
- `frontend/nginx.conf`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/playwright.config.ts`
- `frontend/public/images/auth.svg`
- `frontend/public/images/backpack.svg`
- `frontend/public/images/chair.svg`
- `frontend/public/images/headphones.svg`
- `frontend/public/images/hero.svg`
- `frontend/public/images/kettle.svg`
- `frontend/public/images/keyboard.svg`
- `frontend/public/images/lamp.svg`
- `frontend/public/images/mark.svg`
- `frontend/public/images/phone.svg`
- `frontend/public/images/speaker.svg`
- `frontend/src/admin.tsx`
- `frontend/src/api.ts`
- `frontend/src/auth.tsx`
- `frontend/src/catalog.tsx`
- `frontend/src/customer.tsx`
- `frontend/src/main.tsx`
- `frontend/src/seller.tsx`
- `frontend/src/styles.css`
- `frontend/src/types.ts`
- `frontend/src/ui.tsx`
- `frontend/tests/marketplace.spec.ts`
- `frontend/tsconfig.json`
- `frontend/vite.config.ts`
- `scripts/generate_compose.py`
- `scripts/seed_frontend.py`
- `services/admin_bff/domain.py`
- `services/catalog/domain.py`
- `services/gateway/main.py`
- `services/gateway/responses.py`
- `services/inventory/domain.py`
- `services/merchant/domain.py`
- `tests/integration/test_frontend_reads.py`

## Финальная подготовка V2 (12.12.2026)

Главная страница открывает явно подписанную демовитрину: серверный attributes-фильтр `showcase=ryadom` выбирает8товаров. Переключатель «Открыть полный каталог» показывает все активные записи, включая исторические тестовые. Названия не используются для скрытия. Поиск, фильтры, total и пагинация рассчитываются существующим API. Для нового товара продавец может добавить характеристику `showcase=ryadom`, чтобы включить его в демовитрину. Обычные товары доступны в полном каталоге. Повтор seed сохраняет цены, изображения, UUID и остатки.

Магазины demo-продавцов называются «Рядом Техника» и «Дом и свет»; основной товар Quiet принадлежит merchant@demo.local. Все5demo-аккаунтов доступны. У pending@demo.local активна авторизация, но профиль продавца ожидает KYC.

Карточка товара повторно читает серверные рейтинг и отзывы каждые2секунды. Раньше однократный снимок агрегата мог устареть, пока Kafka уже публиковала новый отзыв. Локального вычисления рейтинга нет. Новые тесты ожидают серверные5,00/1 после отзыва и0 после hide.

Новые проверки V2: backend47passed/2skipped/46,62с; Playwright7/7/24,0с; без HTTP mocks. Два crash-теста не запускались. Chrome desktop/mobile проверены; Safari/Firefox не проверялись. Новый единый отчёт подготовлен отдельно от неизменённых оригиналов SRS2_SUBMISSION. GitHub не обновляется.
