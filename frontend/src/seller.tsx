import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router";
import {
  date,
  download,
  idempotency,
  clearIdempotency,
  money,
  post,
  request,
} from "./api";
import type {
  Category,
  Document,
  Inventory,
  Ledger,
  Merchant,
  OrderItem,
  Product,
} from "./types";
import {
  Empty,
  ErrorBox,
  Field,
  formValues,
  Icon,
  Modal,
  PageHead,
  Pagination,
  Picture,
  Spinner,
  Status,
  useAction,
  useLoad,
  useToast,
} from "./ui";
export function SellerLayout() {
  const profile = useLoad(() => request<Merchant>("/merchant/profile"));
  return (
    <>
      <PageHead
        eyebrow="КАБИНЕТ ПРОДАВЦА"
        title={profile.data?.store_name || "Мой магазин"}
        description="Товары, заказы и финансы в одном месте."
        action={profile.data && <Status value={profile.data.status} />}
      />
      <nav className="tabs">
        <NavLink to="/seller" end>
          Товары
        </NavLink>
        <NavLink to="/seller/orders">Заказы</NavLink>
        <NavLink to="/seller/finance">Финансы</NavLink>
        <NavLink to="/seller/settings">Документы и настройки</NavLink>
      </nav>
      {profile.error ? <ErrorBox error={profile.error} /> : null}
      {profile.data?.status === "pending" && (
        <div className="notice">
          Магазин ожидает проверки. Загрузите учебный документ в разделе
          «Документы и настройки», затем администратор сможет одобрить магазин.
        </div>
      )}
      <Outlet />
    </>
  );
}
function ProductForm({
  product,
  onSave,
  onClose,
}: {
  product?: Product;
  onSave: () => void;
  onClose: () => void;
}) {
  const [categoryId, setCategoryId] = useState(product?.category_id || 1);
  const categories = useLoad(() =>
      request<Category[]>("/categories", { public: true }),
    ),
    a = useAction();
  return (
    <Modal
      title={product ? "Редактировать товар" : "Новый товар"}
      onClose={onClose}
    >
      <form
        onSubmit={(e) => {
          const v = formValues(e);
          void a.run(async () => {
            const attributes: Record<string, string> = {};
            for (const line of v.attributes.split("\n")) {
              const index = line.indexOf("=");
              if (index > 0)
                attributes[line.slice(0, index).trim()] = line
                  .slice(index + 1)
                  .trim();
              else if (line.trim())
                throw new Error(
                  "Характеристики задаются в формате название=значение, по одной на строку.",
                );
            }
            const body = {
              title: v.title,
              description: v.description,
              price: v.price,
              category_id: Number(v.category_id),
              status: v.status,
              images: [v.image],
              attributes,
            };
            await request(product ? "/products/" + product.id : "/products", {
              method: product ? "PATCH" : "POST",
              body,
            });
            onSave();
          });
        }}
      >
        <Field label="Название товара">
          <input
            name="title"
            required
            maxLength={300}
            defaultValue={product?.title}
          />
        </Field>
        <Field label="Описание">
          <textarea
            name="description"
            maxLength={10000}
            rows={3}
            defaultValue={product?.description || ""}
          />
        </Field>
        <div className="two-columns">
          <Field label="Категория">
            <select
              name="category_id"
              value={categoryId}
              onChange={(e) => setCategoryId(Number(e.target.value))}
            >
              {categories.data?.map((c) => (
                <option value={c.id} key={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Цена, ₸">
            <input
              name="price"
              type="number"
              step="0.01"
              min="0.01"
              max="9999999999.99"
              required
              defaultValue={product?.price}
            />
          </Field>
        </div>
        <Field label="Статус">
          <select name="status" defaultValue={product?.status || "active"}>
            <option value="active">Активен</option>
            <option value="draft">Черновик</option>
            <option value="archived">В архиве</option>
          </select>
        </Field>
        <Field label="Иллюстрация">
          <select
            name="image"
            defaultValue={
              product?.images[0]?.url.startsWith("/images/")
                ? product.images[0].url
                : "/images/headphones.svg"
            }
          >
            <option value="/images/headphones.svg">Наушники</option>
            <option value="/images/lamp.svg">Лампа</option>
            <option value="/images/keyboard.svg">Клавиатура</option>
            <option value="/images/speaker.svg">Колонка</option>
            <option value="/images/kettle.svg">Чайник</option>
            <option value="/images/chair.svg">Кресло</option>
            <option value="/images/backpack.svg">Рюкзак</option>
            <option value="/images/phone.svg">Телефон</option>
          </select>
        </Field>
        <Field label="Характеристики" hint="По одной на строку: color=black">
          <textarea
            name="attributes"
            rows={3}
            defaultValue={Object.entries(product?.attributes || {})
              .map(([k, v]) => k + "=" + v)
              .join("\n")}
          />
        </Field>
        {categories.error ? <ErrorBox error={categories.error} /> : null}
        {a.error ? <ErrorBox error={a.error} /> : null}
        <button className="primary wide" disabled={a.busy || !categories.data}>
          {a.busy ? "Сохраняем…" : "Сохранить товар"}
        </button>
      </form>
    </Modal>
  );
}
function StockForm({
  product,
  onSave,
  onClose,
}: {
  product: Product;
  onSave: () => void;
  onClose: () => void;
}) {
  const s = useLoad(() =>
      request<Inventory>("/merchant/inventory/" + product.id),
    ),
    a = useAction();
  return (
    <Modal title="Складской остаток" onClose={onClose}>
      <p>{product.title}</p>
      {s.data && (
        <p className="muted">
          На складе: {s.data.stock_quantity} · В резерве:{" "}
          {s.data.reserved_quantity}
        </p>
      )}
      {!!s.error && (
        <p className="small muted">Остаток ещё не задан или недоступен.</p>
      )}
      <form
        onSubmit={(e) => {
          const v = formValues(e);
          void a.run(async () => {
            await request("/merchant/inventory/" + product.id, {
              method: "PUT",
              body: { stock_quantity: Number(v.stock) },
            });
            onSave();
          });
        }}
      >
        <Field
          label="Общее количество на складе"
          hint="Количество включает действующие резервы. Уменьшить ниже резервов нельзя."
        >
          <input
            key={s.data?.stock_quantity ?? "new"}
            name="stock"
            type="number"
            min={s.data?.reserved_quantity || 0}
            max="10000000"
            required
            defaultValue={s.data?.stock_quantity ?? 0}
          />
        </Field>
        {a.error ? <ErrorBox error={a.error} /> : null}
        <button className="primary" disabled={a.busy}>
          Сохранить остаток
        </button>
      </form>
    </Modal>
  );
}
export function SellerProducts() {
  const [offset, setOffset] = useState(0);
  const data = useLoad(
      () => request<Product[]>("/merchant/products?limit=12&offset=" + offset),
      [offset],
    ),
    a = useAction(),
    toast = useToast();
  const [edit, setEdit] = useState<Product | "new" | null>(null),
    [stock, setStock] = useState<Product | null>(null),
    [archive, setArchive] = useState<Product | null>(null);
  return (
    <>
      <PageHead
        title="Товары магазина"
        description="После создания товара укажите складской остаток."
        action={
          <button className="primary" onClick={() => setEdit("new")}>
            <Icon name="plus" />
            Добавить товар
          </button>
        }
      />
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : data.data.length ? (
        <>
          <div className="table-wrap panel">
            <table>
              <thead>
                <tr>
                  <th>Товар</th>
                  <th>Цена</th>
                  <th>Статус</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {data.data.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <div className="table-product">
                        <Picture product={p} />
                        <strong>{p.title}</strong>
                      </div>
                    </td>
                    <td className="nowrap">{money(p.price)}</td>
                    <td>
                      <Status value={p.status} />
                    </td>
                    <td>
                      <div className="actions">
                        <button
                          className="text-button"
                          disabled={p.status === "blocked"}
                          onClick={() => setEdit(p)}
                        >
                          Изменить
                        </button>
                        <button
                          className="text-button"
                          onClick={() => setStock(p)}
                        >
                          Остаток
                        </button>
                        <button
                          className="text-button muted"
                          disabled={
                            p.status === "archived" || p.status === "blocked"
                          }
                          onClick={() => setArchive(p)}
                        >
                          В архив
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            offset={offset}
            size={12}
            more={data.data.length === 12}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="Пока нет товаров">
          Создайте первый товар и задайте остаток.
        </Empty>
      )}
      {edit && (
        <ProductForm
          product={edit === "new" ? undefined : edit}
          onClose={() => setEdit(null)}
          onSave={() => {
            setEdit(null);
            data.reload();
            toast("Товар сохранён");
          }}
        />
      )}
      {stock && (
        <StockForm
          product={stock}
          onClose={() => setStock(null)}
          onSave={() => {
            setStock(null);
            toast("Складской остаток обновлён");
          }}
        />
      )}
      {archive && (
        <Modal title="Архивировать товар?" onClose={() => setArchive(null)}>
          <p>«{archive.title}» перестанет отображаться в каталоге.</p>
          {a.error ? <ErrorBox error={a.error} /> : null}
          <button
            className="primary"
            disabled={a.busy}
            onClick={() =>
              void a.run(async () => {
                await request("/products/" + archive.id, {
                  method: "PATCH",
                  body: { status: "archived" },
                });
                setArchive(null);
                data.reload();
                toast("Товар перенесён в архив");
              })
            }
          >
            Архивировать
          </button>
        </Modal>
      )}
    </>
  );
}
export function SellerOrders() {
  const [offset, setOffset] = useState(0);
  const data = useLoad(
      () =>
        request<{ items: OrderItem[] }>(
          "/merchant/orders?limit=50&offset=" + offset,
        ),
      [offset],
    ),
    a = useAction(),
    toast = useToast();
  const [shipments, setShipments] = useState<Record<string, string>>(() => {
    try {
      return JSON.parse(sessionStorage.getItem("ryadom.shipments") || "{}");
    } catch {
      return {};
    }
  });
  const groups = Object.groupBy(data.data?.items || [], (i) => i.order_id);
  return (
    <>
      <PageHead
        title="Заказы к обработке"
        description="Здесь видны только позиции вашего магазина: оплаченные, на сборке и в доставке."
        action={
          <button className="secondary" onClick={data.reload}>
            Обновить
          </button>
        }
      />
      {a.error ? <ErrorBox error={a.error} /> : null}
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : data.data.items.length ? (
        <>
          {Object.entries(groups).map(([id, items]) => (
            <section className="panel section-card" key={id}>
              <p className="small muted">
                Заказ №{id.slice(0, 8).toUpperCase()}
              </p>
              <div className="row-between">
                <h3>{items?.map((i) => i.product_title).join(", ")}</h3>
                <Status value={items?.[0].item_status || ""} />
              </div>
              {items?.map((i) => (
                <div className="row-between order-line" key={i.id}>
                  <span>
                    {i.product_title} × {i.quantity}
                  </span>
                  <strong>{money(i.price_at_purchase)}</strong>
                </div>
              ))}
              <div className="actions">
                {items?.every((i) => i.item_status === "paid") && (
                  <button
                    className="primary"
                    disabled={a.busy}
                    onClick={() =>
                      void a.run(async () => {
                        await post(`/merchant/orders/${id}/confirm`);
                        data.reload();
                        toast("Сборка подтверждена");
                      })
                    }
                  >
                    Подтвердить сборку
                  </button>
                )}
                {items?.every((i) => i.item_status === "assembling") && (
                  <button
                    className="primary"
                    disabled={a.busy}
                    onClick={() =>
                      void a.run(async () => {
                        const shipment = await post<{ shipment_id: string }>(
                          `/merchant/orders/${id}/dispatch`,
                        );
                        const next = {
                          ...shipments,
                          [id]: shipment.shipment_id,
                        };
                        setShipments(next);
                        sessionStorage.setItem(
                          "ryadom.shipments",
                          JSON.stringify(next),
                        );
                        data.reload();
                        toast("Заказ передан в логистику");
                      })
                    }
                  >
                    Передать в доставку
                  </button>
                )}
                {items?.every((i) => i.item_status === "shipped") && (
                  <button
                    className="secondary"
                    disabled={a.busy}
                    onClick={() =>
                      void a.run(async () => {
                        let shipmentId = shipments[id];
                        if (!shipmentId) {
                          const shipment = await post<{ shipment_id: string }>(
                            `/merchant/orders/${id}/dispatch`,
                          );
                          shipmentId = shipment.shipment_id;
                        }
                        await post(`/mock-logistics/${shipmentId}/deliver`);
                        data.reload();
                        toast("Учебная логистика подтвердила доставку");
                      })
                    }
                  >
                    Демо: подтвердить доставку
                  </button>
                )}
              </div>
            </section>
          ))}
          <Pagination
            offset={offset}
            size={50}
            more={data.data.items.length === 50}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="Новых заказов пока нет">
          Оплаченные заказы появятся здесь автоматически. Доставленные позиции в
          этой очереди не отображаются.
        </Empty>
      )}
    </>
  );
}
export function Finance() {
  const [query, setQuery] = useState(""),
    [offset, setOffset] = useState(0);
  const data = useLoad(
      () =>
        request<Ledger>(
          `/merchant/transactions?limit=25&offset=${offset}${query ? "&" + query : ""}`,
        ),
      [query, offset],
    ),
    a = useAction(),
    toast = useToast();
  const [payout, setPayout] = useState(false);
  return (
    <>
      <PageHead
        title="Финансы"
        description="Проводки, комиссия и доступный баланс магазина."
        action={
          <button className="primary" onClick={() => setPayout(true)}>
            Запросить выплату
          </button>
        }
      />
      <div className="panel balance-card">
        <div>
          <span className="muted">Доступный баланс</span>
          <strong>
            {data.data ? money(data.data.balance, data.data.currency) : "—"}
          </strong>
        </div>
        <Icon name="shield" size={32} />
        <span className="small muted">
          Учебный финансовый реестр
          <br />
          Без настоящих банковских переводов
        </span>
      </div>
      <form
        className="panel filter-bar"
        onSubmit={(e) => {
          const v = formValues(e);
          const p = new URLSearchParams();
          if (v.from) p.set("from", new Date(v.from).toISOString());
          if (v.to) p.set("to", new Date(v.to).toISOString());
          if (v.status) p.set("status", v.status);
          setQuery(p.toString());
          setOffset(0);
        }}
      >
        <Field label="С даты">
          <input name="from" type="datetime-local" />
        </Field>
        <Field label="По дату">
          <input name="to" type="datetime-local" />
        </Field>
        <Field label="Статус">
          <select name="status">
            <option value="">Все</option>
            <option value="posted">Проведена</option>
            <option value="pending">Ожидает</option>
            <option value="failed">Ошибка</option>
          </select>
        </Field>
        <button className="secondary">Применить</button>
      </form>
      <div className="row-between">
        <p className="small muted">Экспорт учитывает выбранные фильтры</p>
        <div className="actions">
          {["csv", "xlsx"].map((format) => (
            <button
              key={format}
              disabled={a.busy}
              className="text-button"
              onClick={() =>
                void a.run(() =>
                  download(
                    `/merchant/transactions/export?format=${format}${query ? "&" + query : ""}`,
                    `transactions.${format}`,
                  ),
                )
              }
            >
              Скачать {format.toUpperCase()}
            </button>
          ))}
        </div>
      </div>
      {a.error ? <ErrorBox error={a.error} /> : null}
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : data.data.items.length ? (
        <>
          <div className="panel table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Дата</th>
                  <th>Операция</th>
                  <th>Сумма</th>
                  <th>Статус</th>
                </tr>
              </thead>
              <tbody>
                {data.data.items.map((t) => (
                  <tr key={t.id}>
                    <td>{date(t.created_at)}</td>
                    <td>
                      <Status value={t.type} />
                    </td>
                    <td className="nowrap">{money(t.amount)}</td>
                    <td>
                      <Status value={t.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            offset={offset}
            size={25}
            more={data.data.items.length === 25}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="Проводок не найдено">
          Попробуйте изменить фильтры или завершите первую продажу.
        </Empty>
      )}
      {payout && (
        <Modal title="Заявка на выплату" onClose={() => setPayout(false)}>
          <form
            onSubmit={(e) => {
              const v = formValues(e);
              void a.run(async () => {
                const body = { amount: v.amount, iban: v.iban };
                const result = await post<{ status: string }>(
                  "/merchant/payouts",
                  body,
                  idempotency("payout", body),
                );
                clearIdempotency("payout", body);
                setPayout(false);
                data.reload();
                toast(
                  result.status === "succeeded"
                    ? "Учебная выплата выполнена"
                    : "Заявка обработана: " + result.status,
                );
              });
            }}
          >
            <p className="muted">
              Используйте только учебный счёт. Реальных переводов нет.
            </p>
            <Field label="Сумма, ₸">
              <input
                name="amount"
                type="number"
                min="0.01"
                step="0.01"
                required
              />
            </Field>
            <Field label="Учебный счёт">
              <input
                name="iban"
                defaultValue="DEMO-KZ-12345678"
                pattern={"DEMO-KZ-[A-Za-z0-9\\-]{4,30}"}
                required
              />
            </Field>
            {a.error ? <ErrorBox error={a.error} /> : null}
            <button className="primary" disabled={a.busy}>
              Подтвердить выплату
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
export function SellerSettings() {
  const docs = useLoad(() => request<Document[]>("/merchant/documents")),
    a = useAction(),
    hook = useAction(),
    toast = useToast();
  return (
    <>
      <PageHead
        title="Документы и настройки"
        description="Верификация продавца и уведомления об оплаченных заказах."
      />
      <div className="two-columns settings-grid">
        <section className="panel section-card">
          <h2>Документы для проверки</h2>
          <p className="small muted">
            Только синтетические PDF или PNG до 2 МиБ. Настоящие документы
            загружать не нужно.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const body = new FormData(form);
              void a.run(async () => {
                await post("/merchant/documents", body);
                docs.reload();
                form.reset();
                toast("Документ передан на проверку");
              });
            }}
          >
            <Field label="Тип документа">
              <input
                name="doc_type"
                required
                maxLength={50}
                defaultValue="Учебный KYC"
              />
            </Field>
            <Field label="Файл">
              <input
                name="file"
                type="file"
                accept="application/pdf,image/png"
                required
              />
            </Field>
            {a.error ? <ErrorBox error={a.error} /> : null}
            <button className="primary" disabled={a.busy}>
              Загрузить документ
            </button>
          </form>
          {docs.error ? (
            <ErrorBox error={docs.error} />
          ) : (
            docs.data?.map((d) => (
              <div className="row-between document-row" key={d.id}>
                <span>
                  {d.doc_type}
                  <small>{date(d.created_at)}</small>
                </span>
                <Status value={d.status} />
              </div>
            ))
          )}
        </section>
        <section className="panel section-card">
          <h2>Webhook магазина</h2>
          <p className="small muted">
            В локальном стенде разрешён только получатель mock-merchant-crm.
            Новый webhook заменяет активную подписку.
          </p>
          <form
            onSubmit={(e) => {
              const v = formValues(e);
              void hook.run(async () => {
                await request("/merchant/webhook", {
                  method: "PUT",
                  body: { url: v.url, secret: v.secret },
                });
                toast("Webhook настроен");
              });
            }}
          >
            <Field label="URL получателя">
              <input
                name="url"
                type="url"
                required
                defaultValue="http://mock-merchant-crm:8000/webhooks/frontend"
              />
            </Field>
            <Field
              label="Секрет подписи"
              hint="Не менее 16 символов; не используйте реальные секреты."
            >
              <input
                name="secret"
                type="password"
                required
                minLength={16}
                maxLength={128}
                autoComplete="new-password"
              />
            </Field>
            {hook.error ? <ErrorBox error={hook.error} /> : null}
            <button className="secondary" disabled={hook.busy}>
              Сохранить webhook
            </button>
          </form>
        </section>
      </div>
      <Link to="/demo" className="text-button">
        Инструкция для демонстрации
      </Link>
    </>
  );
}
