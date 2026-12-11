import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import {
  clearIdempotency,
  date,
  decimal,
  idempotency,
  minor,
  money,
  post,
  request,
} from "./api";
import type { Address, Cart, Intent, Order, Product } from "./types";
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
export function AddressForm({
  onSave,
  onCancel,
}: {
  onSave: (a: Address) => void;
  onCancel?: () => void;
}) {
  const a = useAction();
  return (
    <form
      onSubmit={(e) => {
        const v = formValues(e);
        void a.run(async () => {
          const address = await post<Address>("/users/me/addresses", {
            ...v,
            is_default: v.is_default === "on",
          });
          onSave(address);
        });
      }}
    >
      <div className="two-columns">
        <Field label="Город">
          <input name="city" required maxLength={100} placeholder="Алматы" />
        </Field>
        <Field label="Улица">
          <input
            name="street"
            required
            maxLength={200}
            placeholder="Название улицы"
          />
        </Field>
        <Field label="Дом">
          <input name="house" required maxLength={50} />
        </Field>
        <Field label="Квартира">
          <input name="apartment" maxLength={50} />
        </Field>
      </div>
      <Field label="Почтовый индекс">
        <input name="postal_code" maxLength={30} />
      </Field>
      <label className="check-label">
        <input type="checkbox" name="is_default" /> Использовать по умолчанию
      </label>
      {a.error ? <ErrorBox error={a.error} /> : null}
      <div className="actions">
        <button className="primary" disabled={a.busy}>
          {a.busy ? "Сохраняем…" : "Сохранить адрес"}
        </button>
        {onCancel && (
          <button type="button" className="secondary" onClick={onCancel}>
            Отмена
          </button>
        )}
      </div>
    </form>
  );
}
export function Addresses() {
  const addresses = useLoad(() => request<Address[]>("/users/me/addresses"));
  const [add, setAdd] = useState(false);
  return (
    <>
      <PageHead
        eyebrow="ЛИЧНЫЙ КАБИНЕТ"
        title="Мои адреса"
        description="Сохранённые адреса доступны при оформлении заказа."
        action={
          <button className="primary" onClick={() => setAdd(true)}>
            <Icon name="plus" />
            Добавить адрес
          </button>
        }
      />
      {addresses.error ? (
        <ErrorBox error={addresses.error} retry={addresses.reload} />
      ) : !addresses.data ? (
        <Spinner />
      ) : addresses.data.length ? (
        <div className="address-grid">
          {addresses.data.map((a) => (
            <article className="panel address-card" key={a.id}>
              <Icon name="truck" />
              <h3>{a.city}</h3>
              <p>
                {a.street}, {a.house}
                {a.apartment ? `, кв. ${a.apartment}` : ""}
              </p>
              {a.is_default && (
                <span className="status status-active">Основной адрес</span>
              )}
            </article>
          ))}
        </div>
      ) : (
        <Empty title="Адресов пока нет">
          Добавьте первый адрес для доставки.
        </Empty>
      )}
      {add && (
        <Modal title="Новый адрес" onClose={() => setAdd(false)}>
          <AddressForm
            onSave={() => {
              setAdd(false);
              addresses.reload();
            }}
          />
        </Modal>
      )}
      <p className="small muted">
        Существующий API поддерживает добавление и просмотр адресов. Для другого
        адреса добавьте новую запись.
      </p>
    </>
  );
}
type CartData = {
  cart: Cart;
  rows: { item: Cart["items"][number]; product: Product | null }[];
};
async function loadCart(): Promise<CartData> {
  const cart = await request<Cart>("/cart");
  const rows = await Promise.all(
    cart.items.map(async (item) => {
      try {
        return {
          item,
          product: await request<Product>("/products/" + item.product_id, {
            public: true,
          }),
        };
      } catch (e) {
        if (e instanceof Error && "status" in e && e.status === 404)
          return { item, product: null };
        throw e;
      }
    }),
  );
  return { cart, rows };
}
export function Basket() {
  const c = useLoad(loadCart),
    a = useAction(),
    navigate = useNavigate();
  const total =
    c.data?.rows.reduce(
      (sum, r) =>
        sum +
        (r.product ? minor(r.product.price) * BigInt(r.item.quantity) : 0n),
      0n,
    ) || 0n;
  async function change(id: string, quantity: number) {
    await request("/cart/items/" + id, {
      method: quantity ? "PATCH" : "DELETE",
      body: quantity ? { quantity } : undefined,
    });
    c.reload();
    window.dispatchEvent(new Event("cart-change"));
  }
  return (
    <>
      <PageHead
        eyebrow="ВАШИ ПОКУПКИ"
        title="Корзина"
        description="Цены и наличие будут повторно проверены при оформлении."
      />
      {c.error ? (
        <ErrorBox error={c.error} retry={c.reload} />
      ) : !c.data ? (
        <Spinner />
      ) : !c.data.rows.length ? (
        <Empty title="В корзине пока пусто">
          <p>Найдите что-нибудь полезное для себя.</p>
          <Link className="button primary" to="/">
            Перейти в каталог
          </Link>
        </Empty>
      ) : (
        <div className="checkout-layout">
          <section className="panel basket-items">
            {c.data.rows.map(({ item, product }) => (
              <article className="basket-item" key={item.id}>
                {product ? (
                  <Picture product={product} />
                ) : (
                  <div className="unavailable-image">
                    <Icon name="box" />
                  </div>
                )}
                <div className="basket-name">
                  {product ? (
                    <Link to={"/products/" + product.id}>{product.title}</Link>
                  ) : (
                    <strong>Товар недоступен</strong>
                  )}
                  <p className="small muted">
                    {product
                      ? money(product.price) + " за штуку"
                      : "Удалите позицию перед оформлением"}
                  </p>
                  <button
                    className="text-button muted"
                    disabled={a.busy}
                    onClick={() => void a.run(() => change(item.id, 0))}
                  >
                    Удалить
                  </button>
                </div>
                <div className="quantity">
                  <button
                    aria-label={"Уменьшить " + (product?.title || "количество")}
                    disabled={a.busy || item.quantity <= 1}
                    onClick={() =>
                      void a.run(() => change(item.id, item.quantity - 1))
                    }
                  >
                    −
                  </button>
                  <span>{item.quantity}</span>
                  <button
                    aria-label={"Увеличить " + (product?.title || "количество")}
                    disabled={a.busy || item.quantity >= 1000}
                    onClick={() =>
                      void a.run(() => change(item.id, item.quantity + 1))
                    }
                  >
                    +
                  </button>
                </div>
                <strong>
                  {product
                    ? money(
                        decimal(minor(product.price) * BigInt(item.quantity)),
                      )
                    : "—"}
                </strong>
              </article>
            ))}
            {a.error ? <ErrorBox error={a.error} /> : null}
          </section>
          <aside className="panel summary-card">
            <h2>Ваш заказ</h2>
            <div className="row-between muted">
              <span>Товары</span>
              <span>
                {c.data.rows.reduce((n, r) => n + r.item.quantity, 0)} шт.
              </span>
            </div>
            <div className="summary-total">
              <span>Итого</span>
              <strong>{money(decimal(total))}</strong>
            </div>
            <button
              className="primary wide"
              disabled={c.data.rows.some((r) => !r.product) || a.busy}
              onClick={() => navigate("/checkout")}
            >
              Оформить заказ <Icon name="arrow" size={18} />
            </button>
            <p className="small muted">
              Точная сумма рассчитывается сервером. Оплата через учебный банк.
            </p>
            <Link to="/" className="text-button">
              Продолжить покупки
            </Link>
          </aside>
        </div>
      )}
    </>
  );
}
export function Checkout() {
  const addresses = useLoad(() => request<Address[]>("/users/me/addresses"));
  const cart = useLoad(loadCart);
  const [selected, setSelected] = useState(""),
    [method, setMethod] = useState("courier"),
    [add, setAdd] = useState(false);
  const a = useAction(),
    navigate = useNavigate();
  useEffect(() => {
    if (addresses.data?.length && !selected)
      setSelected(
        (addresses.data.find((v) => v.is_default) || addresses.data[0]).id,
      );
  }, [addresses.data, selected]);
  const total =
    cart.data?.rows.reduce(
      (n, r) =>
        n + (r.product ? minor(r.product.price) * BigInt(r.item.quantity) : 0n),
      0n,
    ) || 0n;
  return (
    <>
      <Link className="back-link" to="/cart">
        ← Назад в корзину
      </Link>
      <PageHead
        title="Оформление заказа"
        description="Укажите адрес и способ получения. Следующий шаг — тестовая оплата."
      />
      {addresses.error ? (
        <ErrorBox error={addresses.error} retry={addresses.reload} />
      ) : null}
      {cart.error ? <ErrorBox error={cart.error} retry={cart.reload} /> : null}
      {!addresses.data || !cart.data ? (
        <Spinner />
      ) : !cart.data.rows.length ? (
        <Empty title="Корзина пуста">
          <Link to="/">Выбрать товары</Link>
        </Empty>
      ) : (
        <form
          className="checkout-layout"
          onSubmit={(e) => {
            e.preventDefault();
            void a.run(async () => {
              const body = { delivery_method: method, address_id: selected };
              const fingerprint = {
                ...body,
                items: cart.data!.cart.items.map((i) => ({
                  id: i.id,
                  quantity: i.quantity,
                })),
              };
              const order = await post<Order>(
                "/orders",
                body,
                idempotency("checkout", fingerprint),
              );
              clearIdempotency("checkout", fingerprint);
              window.dispatchEvent(new Event("cart-change"));
              navigate("/orders/" + order.id);
            });
          }}
        >
          <div>
            <section className="panel section-card">
              <h2>
                <span className="step-number">1</span> Адрес получения
              </h2>
              {addresses.data.map((address) => (
                <label
                  className={`choice ${selected === address.id ? "selected" : ""}`}
                  key={address.id}
                >
                  <input
                    type="radio"
                    name="address"
                    required
                    checked={selected === address.id}
                    onChange={() => setSelected(address.id)}
                  />
                  <span>
                    <strong>{address.city}</strong>
                    <small>
                      {address.street}, {address.house}
                      {address.apartment ? `, кв. ${address.apartment}` : ""}
                    </small>
                  </span>
                </label>
              ))}
              <button
                className="text-button"
                type="button"
                onClick={() => setAdd(true)}
              >
                + Добавить новый адрес
              </button>
            </section>
            <section className="panel section-card">
              <h2>
                <span className="step-number">2</span> Способ получения
              </h2>
              {[
                ["courier", "Курьером", "На указанный адрес"],
                [
                  "pickup",
                  "Самовывоз",
                  "Адрес используется как контактный для заказа",
                ],
              ].map(([value, label, description]) => (
                <label
                  className={`choice ${method === value ? "selected" : ""}`}
                  key={value}
                >
                  <input
                    type="radio"
                    name="delivery"
                    checked={method === value}
                    onChange={() => setMethod(value)}
                  />
                  <span>
                    <strong>{label}</strong>
                    <small>{description}</small>
                  </span>
                </label>
              ))}
            </section>
          </div>
          <aside className="panel summary-card">
            <h2>Ваш заказ</h2>
            {cart.data.rows.map((r) => (
              <div className="summary-line" key={r.item.id}>
                <span>
                  {r.product?.title || "Недоступный товар"} × {r.item.quantity}
                </span>
              </div>
            ))}
            <div className="summary-total">
              <span>Итого</span>
              <strong>{money(decimal(total))}</strong>
            </div>
            {a.error ? <ErrorBox error={a.error} /> : null}
            <button
              className="primary wide"
              disabled={
                a.busy || !selected || cart.data.rows.some((r) => !r.product)
              }
            >
              {a.busy ? "Создаём заказ…" : "Создать заказ"}
            </button>
            <p className="small muted">
              Товары резервируются на 15 минут. При недостаточном остатке сервер
              отклонит заказ.
            </p>
          </aside>
        </form>
      )}
      {add && (
        <Modal title="Новый адрес" onClose={() => setAdd(false)}>
          <AddressForm
            onSave={(address) => {
              setSelected(address.id);
              addresses.reload();
              setAdd(false);
            }}
          />
        </Modal>
      )}
    </>
  );
}
export function Orders() {
  const [offset, setOffset] = useState(0);
  const orders = useLoad(
    () => request<Order[]>("/orders?limit=12&offset=" + offset),
    [offset],
  );
  return (
    <>
      <PageHead
        eyebrow="ЛИЧНЫЙ КАБИНЕТ"
        title="Мои заказы"
        description="Покупки, оплата и история доставки."
      />
      {orders.error ? (
        <ErrorBox error={orders.error} retry={orders.reload} />
      ) : !orders.data ? (
        <Spinner />
      ) : orders.data.length ? (
        <>
          <div className="order-list">
            {orders.data.map((o) => (
              <Link
                className="panel order-preview"
                key={o.id}
                to={"/orders/" + o.id}
              >
                <div>
                  <span className="small muted">{date(o.created_at)}</span>
                  <h3>{o.items.map((i) => i.product_title).join(", ")}</h3>
                  <span className="small muted">
                    {o.items.reduce((n, i) => n + i.quantity, 0)} шт. ·{" "}
                    {o.delivery_method === "courier" ? "Курьер" : "Самовывоз"}
                  </span>
                </div>
                <Status value={o.status} />
                <strong>{money(o.total_amount, o.currency)}</strong>
                <Icon name="arrow" />
              </Link>
            ))}
          </div>
          <Pagination
            offset={offset}
            size={12}
            more={orders.data.length === 12}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="Покупки ещё впереди">
          <Link className="button primary" to="/">
            Выбрать первый товар
          </Link>
        </Empty>
      )}
    </>
  );
}
function Payment({ order, onChange }: { order: Order; onChange: () => void }) {
  const a = useAction();
  const [intent, setIntent] = useState<Intent | null>(null),
    [method, setMethod] = useState("mock_tok_success"),
    [result, setResult] = useState("");
  return (
    <section className="panel section-card">
      <h2>Тестовая оплата</h2>
      <p className="muted">
        Это учебный mock-bank. Настоящие банковские данные не нужны.
      </p>
      {!intent ? (
        <button
          className="primary"
          disabled={a.busy}
          onClick={() =>
            void a.run(async () => {
              const body = { order_id: order.id };
              const next = await post<Intent>(
                "/payments/intents",
                body,
                idempotency("payment", body),
              );
              setIntent(next);
              setResult(next.status);
              onChange();
            })
          }
        >
          {a.busy ? "Готовим оплату…" : "Перейти к оплате"}
        </button>
      ) : (
        <>
          <div className="test-bank">
            <Icon name="shield" />
            <div>
              <strong>Учебный банк · 3D Secure</strong>
              <p className="small">
                Подтвердите операцию на {money(intent.amount, intent.currency)}
              </p>
            </div>
          </div>
          {!["succeeded", "failed", "blocked", "refunded"].includes(result) && (
            <>
              <Field label="Способ тестовой оплаты">
                <select
                  value={method}
                  onChange={(e) => setMethod(e.target.value)}
                >
                  {[
                    ["mock_tok_success", "Тестовая карта · успешная оплата"],
                    ["mock_alt_success", "Альтернативный способ · успешно"],
                    ["mock_tok_fail", "Тестовый отказ банка"],
                    ["mock_tok_fraud", "Подозрительная операция · fraud"],
                  ]
                    .filter(([v]) => intent.methods.includes(v))
                    .map(([v, label]) => (
                      <option value={v} key={v}>
                        {label}
                      </option>
                    ))}
                </select>
              </Field>
              <button
                className="primary"
                disabled={a.busy}
                onClick={() =>
                  void a.run(async () => {
                    const response = await post<{ status: string }>(
                      `/mock-bank/challenges/${intent.challenge_id}/confirm`,
                      { method },
                    );
                    setResult(response.status);
                    onChange();
                  })
                }
              >
                {a.busy ? "Подтверждаем…" : "Подтвердить тестовую оплату"}
              </button>
            </>
          )}
          {result && result !== "requires_action" && (
            <div className="notice">
              <Status value={result} />
              <p>
                {result === "succeeded"
                  ? "Банк подтвердил оплату. Статус заказа обновляется автоматически."
                  : result === "failed"
                    ? "Банк отклонил оплату. Заказ будет завершён, резерв освобождён. Создайте новый заказ для повторной покупки."
                    : "Проверьте статус заказа."}
              </p>
            </div>
          )}
        </>
      )}
      {a.error ? <ErrorBox error={a.error} /> : null}
    </section>
  );
}
function ReviewForm({
  item,
  onClose,
}: {
  item: Order["items"][number];
  onClose: () => void;
}) {
  const a = useAction(),
    toast = useToast();
  return (
    <Modal title="Отзыв о покупке" onClose={onClose}>
      <p>{item.product_title}</p>
      <form
        onSubmit={(e) => {
          const v = formValues(e);
          void a.run(async () => {
            await post("/reviews", {
              product_id: item.product_id,
              order_item_id: item.id,
              rating: Number(v.rating),
              comment: v.comment,
            });
            toast("Отзыв отправлен. Рейтинг обновится через несколько секунд.");
            onClose();
          });
        }}
      >
        <Field label="Оценка">
          <select name="rating" defaultValue="5">
            {[5, 4, 3, 2, 1].map((n) => (
              <option value={n} key={n}>
                {n} {"★".repeat(n)}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Ваши впечатления">
          <textarea
            name="comment"
            rows={4}
            maxLength={5000}
            placeholder="Что вам понравилось?"
          />
        </Field>
        {a.error ? <ErrorBox error={a.error} /> : null}
        <button className="primary" disabled={a.busy}>
          Опубликовать отзыв
        </button>
      </form>
    </Modal>
  );
}
export function OrderDetail() {
  const { id } = useParams();
  const order = useLoad(() => request<Order>("/orders/" + id), [id]);
  const [review, setReview] = useState<Order["items"][number] | null>(null);
  const [pollError, setPollError] = useState<unknown>(null);
  const inFlight = useRef(false);
  useEffect(() => {
    if (
      !order.data ||
      ["failed", "cancelled", "refunded", "delivered"].includes(
        order.data.status,
      )
    )
      return;
    const timer = setInterval(async () => {
      if (inFlight.current || document.hidden) return;
      inFlight.current = true;
      try {
        order.setData(await request<Order>("/orders/" + id));
        setPollError(null);
      } catch (e) {
        setPollError(e);
      } finally {
        inFlight.current = false;
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [id, order.data?.status]);
  if (order.error) return <ErrorBox error={order.error} retry={order.reload} />;
  if (!order.data) return <Spinner />;
  const o = order.data;
  return (
    <>
      <Link className="back-link" to="/orders">
        ← Все заказы
      </Link>
      <PageHead
        title="Ваш заказ"
        description={
          "Заказ №" +
          o.id.slice(0, 8).toUpperCase() +
          " · Создан " +
          date(o.created_at)
        }
        action={
          <button className="secondary" onClick={order.reload}>
            Обновить статус
          </button>
        }
      />
      {pollError ? <ErrorBox error={pollError} /> : null}
      <div className="checkout-layout">
        <div>
          <section className="panel section-card">
            <div className="row-between">
              <h2>Товары в заказе</h2>
              <Status value={o.status} />
            </div>
            {o.items.map((i) => (
              <div className="order-item" key={i.id}>
                <div>
                  <Link to={"/products/" + i.product_id}>
                    <strong>{i.product_title}</strong>
                  </Link>
                  <p className="small muted">
                    {i.quantity} шт. × {money(i.price_at_purchase)}
                  </p>
                  <Status value={i.item_status} />
                </div>
                <div>
                  <strong>
                    {money(
                      decimal(minor(i.price_at_purchase) * BigInt(i.quantity)),
                    )}
                  </strong>
                  {i.item_status === "delivered" && (
                    <button
                      className="text-button"
                      onClick={() => setReview(i)}
                    >
                      Оставить отзыв
                    </button>
                  )}
                </div>
              </div>
            ))}
          </section>
          {o.status === "pending" && (
            <Payment
              order={o}
              onChange={() =>
                void request<Order>("/orders/" + id)
                  .then((v) => {
                    order.setData(v);
                    setPollError(null);
                  })
                  .catch(setPollError)
              }
            />
          )}
          <section className="panel section-card">
            <h2>История заказа</h2>
            <ol className="timeline">
              {o.history.map((h) => (
                <li key={h.id}>
                  <span className="timeline-dot" />
                  <div>
                    <strong>
                      {(
                        {
                          pending: "Заказ создан",
                          paid: "Оплата получена",
                          assembling: "Продавец собирает заказ",
                          shipped: "Передан в доставку",
                          delivered: "Заказ доставлен",
                          failed: "Оплата не выполнена",
                          cancelled: "Заказ отменён",
                          refunded: "Возврат оформлен",
                        } as Record<string, string>
                      )[h.status] || h.status}
                    </strong>
                    <small>{date(h.changed_at)}</small>
                    {h.comment && <p>{h.comment}</p>}
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </div>
        <aside className="panel summary-card">
          <h2>Получение</h2>
          <p>
            <strong>
              {o.delivery_method === "courier" ? "Курьером" : "Самовывоз"}
            </strong>
          </p>
          <p className="muted">
            {o.shipping_address.city}, {o.shipping_address.street},{" "}
            {o.shipping_address.house}
            {o.shipping_address.apartment
              ? `, кв. ${o.shipping_address.apartment}`
              : ""}
          </p>
          <div className="summary-total">
            <span>Сумма заказа</span>
            <strong>{money(o.total_amount, o.currency)}</strong>
          </div>
          <p className="small muted">
            Сумма зафиксирована при оформлении заказа.
          </p>
        </aside>
      </div>
      {review && <ReviewForm item={review} onClose={() => setReview(null)} />}
    </>
  );
}
