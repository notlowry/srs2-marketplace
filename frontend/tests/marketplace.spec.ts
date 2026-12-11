import {
  test,
  expect,
  type Page,
  type APIRequestContext,
} from "@playwright/test";
import { mkdir } from "node:fs/promises";
const password = "Test-Password-2026!";
const demoPassword = "Demo-Password-2026!";
const name = "UI-" + Date.now();
let merchantEmail = "",
  customerEmail = "",
  productId = "",
  productTitle = "",
  orderId = "",
  reviewComment = "";
let adminToken = "",
  sellerToken = "",
  customerToken = "";
let expectedBalanceMinor = 0n;
const balanceLabel = (amount: bigint) =>
  `${(amount / 100n).toLocaleString("ru-RU")}${amount % 100n ? "," + (amount % 100n).toString().padStart(2, "0") : ""} ₸`;
async function api(
  request: APIRequestContext,
  method: string,
  path: string,
  body?: unknown,
  token?: string,
  key?: string,
) {
  const r = await request.fetch("/v1" + path, {
    method,
    data: body,
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(key ? { "Idempotency-Key": key } : {}),
    },
  });
  expect(
    r.ok(),
    `${method} ${path}: ${r.status()} ${await r.text()}`,
  ).toBeTruthy();
  return r.json();
}
async function token(
  request: APIRequestContext,
  email: string,
  pw = demoPassword,
) {
  return (await api(request, "POST", "/auth/login", { email, password: pw }))
    .access_token as string;
}
async function login(page: Page, email: string, pw = demoPassword) {
  await page.goto("/login");
  if (
    await page.getByRole("button", { name: "Выйти", exact: true }).isVisible()
  ) {
    await page.getByRole("button", { name: "Выйти", exact: true }).click();
    await page.goto("/login");
  }
  await page.getByLabel("Электронная почта").fill(email);
  await page.getByLabel("Пароль", { exact: true }).fill(pw);
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Выйти", exact: true }),
  ).toBeVisible();
}
async function findAcrossPages(page: Page, text: string) {
  await expect(page.locator(".pagination")).toBeVisible();
  for (let i = 0; i < 80; i++) {
    if (
      await page.getByRole("heading", { name: text, exact: true }).isVisible()
    )
      return;
    const next = page.getByRole("button", { name: "Далее", exact: true });
    if (!(await next.isEnabled())) {
      await expect(
        page.getByRole("heading", { name: text, exact: true }),
      ).toBeVisible();
      return;
    }
    await next.click();
    await expect(
      page.getByRole("status").filter({ hasText: "Загружаем" }),
    ).toHaveCount(0);
  }
  throw new Error("Не найдена отдельная тестовая сущность: " + text);
}
async function shot(page: Page, file: string) {
  await page.locator("img").evaluateAll(async (images) => {
    await Promise.all(
      (images as HTMLImageElement[]).map((image) => {
        image.loading = "eager";
        return image.decode().catch(() => {});
      }),
    );
  });
  await mkdir("../artifacts/public/frontend/final-screenshots", {
    recursive: true,
  });
  if (file === "09-product-review.png") {
    await page.locator(".main-content").screenshot({
      path: "../artifacts/public/frontend/final-screenshots/" + file,
    });
    return;
  }
  await page.screenshot({
    path: "../artifacts/public/frontend/final-screenshots/" + file,
    fullPage: false,
  });
}
const browserErrors = new WeakMap<Page, string[]>();
test.beforeEach(async ({ page }) => {
  const errors: string[] = [];
  browserErrors.set(page, errors);
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  page.on("response", (r) => {
    if (
      r.status() >= 400 &&
      /\/(assets|images)\//.test(new URL(r.url()).pathname)
    )
      errors.push("Asset " + r.status() + ": " + r.url());
  });
});
test.afterEach(async ({ page }) => {
  expect(
    browserErrors.get(page) || [],
    "Критические ошибки браузера/статических ресурсов",
  ).toEqual([]);
});
test.describe.serial("Настоящий marketplace через HTTPS и Chrome", () => {
  test("Витрина, фильтры, мобильный экран и Swagger", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Каталог товаров" }),
    ).toBeVisible();
    await expect(page.locator(".product-card").first()).toBeVisible();
    await shot(page, "01-catalog-desktop.png");
    await page.getByPlaceholder("Название товара").fill("Quiet");
    await page.getByRole("button", { name: "Найти", exact: true }).click();
    await expect(page.locator(".product-name").first()).toHaveText(
      "Наушники Quiet",
    );
    await page.getByLabel("Категория", { exact: true }).selectOption("1");
    await page.getByLabel("Рейтинг от", { exact: true }).selectOption("5");
    await page.getByRole("button", { name: "Применить фильтры" }).click();
    await expect(
      page.getByRole("heading", { name: "Ничего не нашлось" }),
    ).toBeVisible();
    await page.getByLabel("Рейтинг от", { exact: true }).selectOption("");
    await page.locator("summary").filter({ hasText: "Характеристики" }).click();
    await page.getByPlaceholder("color", { exact: true }).fill("color");
    await page.getByPlaceholder("black", { exact: true }).fill("green");
    await page.getByRole("button", { name: "Применить фильтры" }).click();
    await expect(page.locator(".product-name").first()).toHaveText(
      "Наушники Quiet",
    );
    await page.getByLabel("Цена от", { exact: true }).fill("9999999");
    await page.getByRole("button", { name: "Применить фильтры" }).click();
    await expect(
      page.getByRole("heading", { name: "Ничего не нашлось" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Сбросить фильтры" }).click();
    await expect(page.getByLabel("Цена от", { exact: true })).toHaveValue("");
    await expect(page.locator(".product-card").first()).toBeVisible();
    await page.goto("/");
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.locator(".product-card").first()).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
    await shot(page, "02-catalog-mobile.png");
    const docs = await page.request.get("/docs");
    expect(docs.status()).toBe(200);
    expect(await docs.text()).toContain("swagger-ui");
    expect((await page.request.get("/openapi.json")).status()).toBe(200);
    expect((await page.request.get("/v1/not-an-api")).status()).toBe(404);
    expect(errors).toEqual([]);
  });
  test("Вход demo-аккаунтами всех трёх ролей и UI RBAC", async ({ page }) => {
    await login(page, "customer@demo.local");
    await page.goto("/seller");
    await expect(
      page.getByRole("heading", { name: "Раздел недоступен" }),
    ).toBeVisible();
    await page.goto("/admin");
    await expect(
      page.getByRole("heading", { name: "Раздел недоступен" }),
    ).toBeVisible();
    await login(page, "merchant@demo.local");
    await expect(
      page.getByRole("heading", { name: "Товары магазина" }),
    ).toBeVisible();
    await page.goto("/admin");
    await expect(
      page.getByRole("heading", { name: "Раздел недоступен" }),
    ).toBeVisible();
    await login(page, "admin@demo.local");
    await expect(
      page.getByRole("heading", { name: "Панель администратора" }),
    ).toBeVisible();
  });
  test("KYC в UI, создание/редактирование товара, остатки и архив", async ({
    page,
    request,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    adminToken = await token(request, "admin@demo.local");
    merchantEmail = name.toLowerCase() + "-seller@example.invalid";
    await api(request, "POST", "/auth/register", {
      email: merchantEmail,
      password,
      role: "merchant",
      store_name: "Учебная мастерская",
      legal_name: "Учебный магазин " + name,
      bin_iin: "DEMO-" + name,
    });
    await login(page, merchantEmail, password);
    await page
      .getByRole("link", { name: "Документы и настройки", exact: true })
      .click();
    await page.getByLabel("Файл", { exact: true }).setInputFiles({
      name: "synthetic-kyc.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.4\nSynthetic UI KYC\n%%EOF"),
    });
    await page.getByRole("button", { name: "Загрузить документ" }).click();
    await expect(page.locator(".document-row")).toHaveCount(1);
    await login(page, "admin@demo.local");
    await findAcrossPages(page, "Учебная мастерская");
    const store = page.locator("section").filter({
      has: page.getByRole("heading", {
        name: "Учебная мастерская",
        exact: true,
      }),
    });
    const documentDownload = page.waitForEvent("download");
    await store.getByRole("button", { name: "Скачать документ" }).click();
    const documentFile = await documentDownload;
    expect(documentFile.suggestedFilename()).toMatch(/\.pdf$/);
    await documentFile.saveAs(
      "../artifacts/public/frontend/synthetic-kyc-ui.pdf",
    );
    await store.getByRole("button", { name: "Одобрить продавца" }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Подтвердить", exact: true })
      .click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await login(page, merchantEmail, password);
    await page.getByRole("button", { name: "Добавить товар" }).click();
    productTitle = "Наушники для учебной покупки";
    await page.getByLabel("Название товара").fill(productTitle);
    await page
      .getByLabel("Описание", { exact: true })
      .fill("Товар для сквозной проверки браузера");
    await page.getByLabel("Цена, ₸", { exact: true }).fill("1234.56");
    await page
      .getByLabel("Характеристики", { exact: true })
      .fill("color=green");
    await page.getByRole("button", { name: "Сохранить товар" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    let row = page.getByRole("row").filter({ hasText: productTitle }).first();
    await row.getByRole("button", { name: "Изменить", exact: true }).click();
    await page
      .getByLabel("Описание", { exact: true })
      .fill("Обновлено через React");
    await page.getByRole("button", { name: "Сохранить товар" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await row.getByRole("button", { name: "Остаток", exact: true }).click();
    await page.getByLabel("Общее количество на складе").fill("5");
    await page.getByRole("button", { name: "Сохранить остаток" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await shot(page, "03-seller-products.png");
    sellerToken = await token(request, merchantEmail, password);
    const products = await api(
      request,
      "GET",
      "/merchant/products",
      undefined,
      sellerToken,
    );
    productId = products.find(
      (p: { title: string }) => p.title === productTitle,
    ).id;
    const selected = products.find((p: { id: string }) => p.id === productId);
    const rate = BigInt(selected.commission_rate.replace(".", ""));
    expectedBalanceMinor = 123456n - (123456n * rate + 5000n) / 10000n;
    expect(products[0].description).toBe("Обновлено через React");
    await page.getByRole("button", { name: "Добавить товар" }).click();
    await page.getByLabel("Название товара").fill(name + " архив");
    await page.getByLabel("Цена, ₸", { exact: true }).fill("100.00");
    await page.getByRole("button", { name: "Сохранить товар" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    row = page.getByRole("row").filter({ hasText: name + " архив" });
    await row.getByRole("button", { name: "В архив", exact: true }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Архивировать", exact: true })
      .click();
    await expect(row.getByText("В архиве", { exact: true })).toBeVisible();
    await page
      .getByRole("link", { name: "Документы и настройки", exact: true })
      .click();
    await page.getByLabel("Секрет подписи").fill("synthetic-ui-webhook-secret");
    await page.getByRole("button", { name: "Сохранить webhook" }).click();
    await expect(
      page.getByText("Webhook настроен", { exact: true }),
    ).toBeVisible();
    expect(errors).toEqual([]);
  });
  test("Регистрация покупателя, адрес, корзина, checkout, 3DS и refresh rotation", async ({
    page,
    request,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    customerEmail = name.toLowerCase() + "-buyer@example.invalid";
    await page.goto("/login");
    await page
      .getByRole("button", { name: "Зарегистрироваться", exact: true })
      .click();
    await page.getByLabel("Электронная почта").fill(customerEmail);
    await page.getByLabel("Пароль", { exact: true }).fill(password);
    await page
      .getByRole("button", { name: "Зарегистрироваться", exact: true })
      .click();
    await expect(
      page.getByRole("button", { name: "Выйти", exact: true }),
    ).toBeVisible();
    await page.goto("/products/" + productId);
    await expect(
      page.getByRole("heading", { name: productTitle }),
    ).toBeVisible();
    await page.getByRole("button", { name: "В корзину", exact: true }).click();
    await expect(
      page.getByText("Товар добавлен в корзину", { exact: true }),
    ).toBeVisible();
    await page.getByRole("link", { name: /Корзина/ }).click();
    await expect(
      page.getByText("1 234,56 ₸", { exact: true }).first(),
    ).toBeVisible();
    await page.getByRole("button", { name: "Удалить", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "В корзине пока пусто" }),
    ).toBeVisible();
    await page.goto("/products/" + productId);
    await page.getByRole("button", { name: "В корзину", exact: true }).click();
    await expect(
      page.getByText("Товар добавлен в корзину", { exact: true }),
    ).toBeVisible();
    await page.goto("/cart");
    await page
      .getByRole("button", { name: "Увеличить " + productTitle })
      .click();
    await expect(
      page.getByText("2 469,12 ₸", { exact: true }).first(),
    ).toBeVisible();
    await page
      .getByRole("button", { name: "Уменьшить " + productTitle })
      .click();
    await page
      .getByRole("button", { name: "Оформить заказ", exact: true })
      .click();
    await page.getByRole("button", { name: "Добавить новый адрес" }).click();
    await page.getByLabel("Город", { exact: true }).fill("Алматы");
    await page.getByLabel("Улица", { exact: true }).fill("Учебная");
    await page.getByLabel("Дом", { exact: true }).fill("7");
    await page.getByRole("button", { name: "Сохранить адрес" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await shot(page, "04-checkout.png");
    let checkoutRequests = 0;
    page.on("request", (r) => {
      if (r.method() === "POST" && new URL(r.url()).pathname === "/v1/orders")
        checkoutRequests++;
    });
    await page
      .getByRole("button", { name: "Создать заказ", exact: true })
      .dblclick();
    await expect(
      page.getByRole("heading", { name: "Ваш заказ", exact: true }),
    ).toBeVisible();
    expect(checkoutRequests).toBe(1);
    await expect(page).toHaveURL(/\/orders\/[0-9a-f-]{36}$/);
    orderId = new URL(page.url()).pathname.split("/").at(-1)!;
    await page.getByRole("button", { name: "Перейти к оплате" }).click();
    await expect(page.getByText("Учебный банк · 3D Secure")).toBeVisible();
    await shot(page, "05-test-3ds.png");
    let bankRequests = 0;
    page.on("request", (r) => {
      if (r.url().includes("/mock-bank/challenges/") && r.method() === "POST")
        bankRequests++;
    });
    await page
      .getByRole("button", { name: "Подтвердить тестовую оплату" })
      .dblclick();
    await expect(page.locator(".order-item .status")).toHaveText("Оплачен", {
      timeout: 30000,
    });
    expect(bankRequests).toBe(1);
    await shot(page, "06-paid-order.png");
    const saved = await page.evaluate(() =>
      JSON.parse(sessionStorage.getItem("ryadom.session")!),
    );
    await page.evaluate(() => {
      const s = JSON.parse(sessionStorage.getItem("ryadom.session")!);
      s.access_token = "expired-test-token";
      sessionStorage.setItem("ryadom.session", JSON.stringify(s));
    });
    await page.reload();
    await expect(
      page.getByRole("heading", { name: "Ваш заказ", exact: true }),
    ).toBeVisible();
    const refreshed = await page.evaluate(() =>
      JSON.parse(sessionStorage.getItem("ryadom.session")!),
    );
    expect(refreshed.refresh_token).not.toBe(saved.refresh_token);
    customerToken = await token(request, customerEmail, password);
    expect(
      (
        await api(
          request,
          "GET",
          "/orders/" + orderId,
          undefined,
          customerToken,
        )
      ).status,
    ).toBe("paid");
    expect(errors).toEqual([]);
  });
  test("Сборка, реальная mock-доставка, финансы, экспорт и выплата", async ({
    page,
  }) => {
    await login(page, merchantEmail, password);
    await page.getByRole("link", { name: "Заказы", exact: true }).click();
    const section = page.locator("section").filter({
      has: page.getByRole("heading", { name: productTitle, exact: true }),
    });
    await section.getByRole("button", { name: "Подтвердить сборку" }).click();
    await expect(
      section.getByText("Собирается", { exact: true }),
    ).toBeVisible();
    await section.getByRole("button", { name: "Передать в доставку" }).click();
    await expect(
      section.getByText("В доставке", { exact: true }),
    ).toBeVisible();
    await shot(page, "07-seller-orders.png");
    await section
      .getByRole("button", { name: "Демо: подтвердить доставку" })
      .click();
    await expect(
      page.getByRole("heading", { name: "Новых заказов пока нет" }),
    ).toBeVisible();
    await page.getByRole("link", { name: "Финансы", exact: true }).click();
    await expect(
      page.getByText(balanceLabel(expectedBalanceMinor), { exact: true }),
    ).toBeVisible();
    await shot(page, "08-finance.png");
    await page.getByLabel("Статус", { exact: true }).selectOption("posted");
    await page.getByRole("button", { name: "Применить", exact: true }).click();
    await expect(
      page.getByRole("cell", { name: "Продажа", exact: true }),
    ).toBeVisible();

    const downloadEvent = page.waitForEvent("download");
    await page
      .getByRole("button", { name: "Скачать CSV", exact: true })
      .click();
    const file = await downloadEvent;
    expect(file.suggestedFilename()).toBe("transactions.csv");
    await file.saveAs("../artifacts/public/frontend/transactions-ui.csv");
    const xlsx = page.waitForEvent("download");
    await page
      .getByRole("button", { name: "Скачать XLSX", exact: true })
      .click();
    await (
      await xlsx
    ).saveAs("../artifacts/public/frontend/transactions-ui.xlsx");
    await page.getByRole("button", { name: "Запросить выплату" }).click();
    await page.getByLabel("Сумма, ₸", { exact: true }).fill("100.00");
    await page.getByRole("button", { name: "Подтвердить выплату" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(
      page.getByText(balanceLabel(expectedBalanceMinor - 10000n), {
        exact: true,
      }),
    ).toBeVisible();
  });
  test("Отзыв после доставки и административная модерация", async ({
    page,
    request,
  }) => {
    await login(page, customerEmail, password);
    await page.goto("/orders/" + orderId);
    await expect(page.locator(".order-item .status")).toHaveText("Доставлен");
    await page.getByRole("button", { name: "Оставить отзыв" }).click();
    reviewComment = "Заказ доставлен. Товар соответствует описанию.";
    await page.getByLabel("Ваши впечатления").fill(reviewComment);
    await page.getByRole("button", { name: "Опубликовать отзыв" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await page.goto("/products/" + productId);
    await expect(page.getByText(reviewComment, { exact: true })).toBeVisible();
    await expect(page.locator(".product-detail .rating")).toContainText("5.00");
    await expect(page.locator(".product-detail .rating")).toContainText(
      "Отзывов: 1",
    );
    await shot(page, "09-product-review.png");
    await login(page, "admin@demo.local");
    await page.getByRole("link", { name: "Отзывы", exact: true }).click();
    const review = page
      .locator("article")
      .filter({ hasText: reviewComment })
      .first();
    await review.getByRole("button", { name: "Скрыть отзыв" }).click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Подтвердить", exact: true })
      .click();
    await expect(review.getByText("Скрыт", { exact: true })).toBeVisible();
    await expect
      .poll(async () => {
        const r = await request.get("/v1/products/" + productId);
        return (await r.json()).reviews_count;
      })
      .toBe(0);
    await shot(page, "10-admin-reviews.png");
    await page.getByRole("link", { name: "Товары", exact: true }).click();
    await expect(
      page.getByRole("row").filter({ hasText: productTitle }).first(),
    ).toBeVisible();
    const row = page.getByRole("row").filter({ hasText: productTitle }).first();
    await row
      .getByRole("button", { name: "Заблокировать", exact: true })
      .click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Подтвердить", exact: true })
      .click();
    await expect(row.getByText("Заблокирован", { exact: true })).toBeVisible();
    expect((await request.get("/v1/products/" + productId)).status()).toBe(404);
  });
  test("Ошибки входа, отказ оплаты, fraud, блокировка пользователя и комиссии", async ({
    page,
    request,
  }) => {
    await page.goto("/login");
    await page.getByLabel("Электронная почта").fill("no-user@example.invalid");
    await page.getByLabel("Пароль", { exact: true }).fill("wrong-password");
    await page.getByRole("button", { name: "Войти", exact: true }).click();
    await expect(page.getByRole("alert")).toContainText(
      "Неверные учётные данные",
    );
    // Отдельные API fixtures, browser выполняет реальное 3DS подтверждение и админские решения.
    const buyer = await api(request, "POST", "/auth/register", {
      email: name.toLowerCase() + "-fraud@example.invalid",
      password,
      role: "customer",
    });
    const buyerEmail = buyer.email;
    const bt = await token(request, buyerEmail, password);
    const address = await api(
      request,
      "POST",
      "/users/me/addresses",
      { city: "Тест", street: "Учебная", house: "1" },
      bt,
    );
    const p = await api(
      request,
      "POST",
      "/products",
      { title: name + " failure", category_id: 1, price: "100.00" },
      sellerToken,
    );
    await api(
      request,
      "PUT",
      "/merchant/inventory/" + p.id,
      { stock_quantity: 3 },
      sellerToken,
    );
    async function order() {
      await api(
        request,
        "POST",
        "/cart/items",
        { product_id: p.id, quantity: 1 },
        bt,
      );
      return api(
        request,
        "POST",
        "/orders",
        { delivery_method: "pickup", address_id: address.id },
        bt,
        crypto.randomUUID(),
      );
    }
    let o = await order();
    await login(page, buyerEmail, password);
    await page.goto("/orders/" + o.id);
    await page.getByRole("button", { name: "Перейти к оплате" }).click();
    await page
      .getByLabel("Способ тестовой оплаты")
      .selectOption("mock_tok_fail");
    await page
      .getByRole("button", { name: "Подтвердить тестовую оплату" })
      .click();
    await expect(page.locator(".order-item .status")).toHaveText("Отменён", {
      timeout: 30000,
    });
    o = await order();
    await page.goto("/orders/" + o.id);
    await page.getByRole("button", { name: "Перейти к оплате" }).click();
    await page
      .getByLabel("Способ тестовой оплаты")
      .selectOption("mock_tok_fraud");
    await page
      .getByRole("button", { name: "Подтвердить тестовую оплату" })
      .click();
    await expect(page.locator(".order-item .status")).toHaveText("Отменён", {
      timeout: 30000,
    });
    o = await order();
    await page.goto("/orders/" + o.id);
    await page.getByRole("button", { name: "Перейти к оплате" }).click();
    await page
      .getByLabel("Способ тестовой оплаты")
      .selectOption("mock_alt_success");
    await page
      .getByRole("button", { name: "Подтвердить тестовую оплату" })
      .click();
    await expect(page.locator(".order-item .status")).toHaveText("Оплачен", {
      timeout: 30000,
    });
    await api(
      request,
      "POST",
      "/cart/items",
      { product_id: p.id, quantity: 3 },
      bt,
    );
    await page.goto("/checkout");
    await page
      .getByRole("button", { name: "Создать заказ", exact: true })
      .click();
    await expect(page.getByRole("alert")).toContainText("Товар закончился");
    await login(page, "admin@demo.local");
    await page.getByRole("link", { name: "Антифрод", exact: true }).click();
    const alert = page.locator("article").first();
    await alert
      .getByRole("button", { name: "Блокировать операцию", exact: true })
      .click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Подтвердить", exact: true })
      .click();
    await expect(
      alert.getByText("Заблокирован", { exact: true }),
    ).toBeVisible();
    await alert
      .getByRole("button", { name: "Блокировать пользователя", exact: true })
      .click();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Подтвердить", exact: true })
      .click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    expect(
      (
        await request.get("/v1/orders", {
          headers: { Authorization: "Bearer " + bt },
        })
      ).status(),
    ).toBe(403);
    await shot(page, "11-admin-fraud.png");
    // Сохраняем ту же ставку: демонстрационный стенд не меняет свои правила.
    const categories = await api(request, "GET", "/categories");
    const category = categories.find((c: { id: number }) => c.id === 1);
    await page.getByRole("link", { name: "Комиссии", exact: true }).click();
    await page
      .getByRole("row")
      .filter({ hasText: "Электроника" })
      .getByRole("button", { name: "Изменить комиссию" })
      .click();
    await page.getByLabel("Комиссия, %").fill(category.commission_rate);
    await page.getByRole("button", { name: "Сохранить комиссию" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
  });
});
