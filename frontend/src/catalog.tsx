import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { money, post, request } from "./api";
import { useSession } from "./auth";
import type { Category, Product, ProductPage, Review } from "./types";
import {
  BackToCatalog,
  Empty,
  ErrorBox,
  Field,
  Icon,
  PageHead,
  Pagination,
  Picture,
  Spinner,
  useAction,
  useLoad,
  useToast,
} from "./ui";
export function AddToCart({
  product,
  available,
}: {
  product: Product;
  available: number | null;
}) {
  const session = useSession(),
    navigate = useNavigate(),
    toast = useToast(),
    a = useAction();
  return (
    <>
      <button
        className="primary"
        disabled={
          a.busy ||
          available === 0 ||
          (!!session && session.user.role !== "customer")
        }
        onClick={() => {
          if (!session) {
            navigate("/login");
            return;
          }
          void a.run(async () => {
            await post("/cart/items", { product_id: product.id, quantity: 1 });
            window.dispatchEvent(new Event("cart-change"));
            toast("Товар добавлен в корзину");
          });
        }}
      >
        <Icon name="bag" size={18} />
        {a.busy
          ? "Добавляем…"
          : available === 0
            ? "Нет в наличии"
            : "В корзину"}
      </button>
      {a.error ? <ErrorBox error={a.error} /> : null}
    </>
  );
}
function ProductCard({ product }: { product: Product }) {
  const stock = useLoad(
    () =>
      request<{ available_quantity: number }>(
        `/products/${product.id}/availability`,
        { public: true },
      ),
    [product.id],
  );
  const available = stock.data?.available_quantity ?? null;
  return (
    <article className="product-card">
      <Link className="product-photo" to={"/products/" + product.id}>
        <Picture product={product} />
        <span className="photo-label">
          {product.category_id === 2 ? "ДЛЯ ДОМА" : "ТЕХНИКА"}
        </span>
      </Link>
      <div className="product-meta">
        <span className="rating">
          <span>★</span> {product.reviews_count ? product.rating_avg : "Новый"}
        </span>
        <span>{product.reviews_count} отзывов</span>
      </div>
      <Link to={"/products/" + product.id} className="product-name">
        {product.title}
      </Link>
      <div className="availability">
        {stock.error
          ? "Остаток уточняется"
          : available === null
            ? "Уточняем наличие…"
            : available > 0
              ? `В наличии · ${available} шт.`
              : "Нет в наличии"}
      </div>
      <div className="product-bottom">
        <strong>{money(product.price)}</strong>
        <AddToCart product={product} available={available} />
      </div>
    </article>
  );
}
export function Catalog() {
  const [params, setParams] = useSearchParams();
  const categories = useLoad(() =>
    request<Category[]>("/categories", { public: true }),
  );
  const [search, setSearch] = useState(params.get("q") || "");
  const offset = Number(params.get("offset") || 0);
  let attribute = ["", ""];
  try {
    attribute =
      (Object.entries(
        JSON.parse(params.get("attributes") || "{}"),
      )[0] as string[]) || attribute;
  } catch {
    /* Ошибочный фильтр будет показан как HTTP 422, без падения UI. */
  }
  const query = new URLSearchParams(params);
  const showcase = params.get("view") !== "all";
  query.delete("view");
  if (showcase) {
    let attrs: Record<string, string> = {};
    try {
      attrs = JSON.parse(params.get("attributes") || "{}");
    } catch {}
    query.set("attributes", JSON.stringify({ ...attrs, showcase: "ryadom" }));
  }
  query.set("limit", "12");
  const products = useLoad(
    () => request<ProductPage>("/products?" + query, { public: true }),
    [params.toString()],
  );
  useEffect(() => setSearch(params.get("q") || ""), [params.get("q")]);
  function update(key: string, value: string) {
    setParams((old) => {
      const p = new URLSearchParams(old);
      value ? p.set(key, value) : p.delete(key);
      p.delete("offset");
      return p;
    });
  }
  return (
    <>
      <section className="catalog-hero">
        <div>
          <div className="eyebrow">МАРКЕТПЛЕЙС РЯДОМ</div>
          <h1>
            Техника и вещи
            <br />
            для дома.
          </h1>
          <p>
            Каталог независимых магазинов.
            <br />
            Покупки и заказы в одном кабинете.
          </p>
          <a className="button primary" href="#catalog">
            Смотреть каталог <Icon name="arrow" size={18} />
          </a>
        </div>
        <img src="/images/hero.svg" alt="Лампа, наушники и предметы для дома" />
        <div className="hero-stamp">
          <Icon name="box" />
          <span>
            Независимые магазины
            <br />
            <strong>Одна удобная корзина</strong>
          </span>
        </div>
      </section>
      <div className="benefits">
        <span>
          <Icon name="truck" /> Курьер или самовывоз
        </span>
        <span>
          <Icon name="shield" /> Продавцы проходят проверку
        </span>
        <span>
          <Icon name="bag" /> Все покупки в одном кабинете
        </span>
      </div>
      <section id="catalog">
        <div className="notice row-between">
          <span>
            {showcase
              ? "Демонстрационная витрина · учебные товары"
              : "Полный каталог · все активные товары"}
          </span>
          <button
            className="text-button"
            onClick={() =>
              setParams((old) => {
                const next = new URLSearchParams(old);
                next.set("view", showcase ? "all" : "demo");
                next.delete("offset");
                return next;
              })
            }
          >
            {showcase ? "Открыть полный каталог" : "Вернуться в демовитрину"}
          </button>
        </div>
        <PageHead
          eyebrow="НАЙДИТЕ СВОЁ"
          title="Каталог товаров"
          action={
            <span className="muted">
              {products.data ? `${products.data.total} товаров` : ""}
            </span>
          }
        />
        <div className="catalog-layout">
          <aside className="filters panel">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                update("q", search);
              }}
            >
              <Field label="Поиск по каталогу">
                <div className="search-input">
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Название товара"
                    maxLength={200}
                  />
                  <button aria-label="Найти">
                    <Icon name="search" size={18} />
                  </button>
                </div>
              </Field>
            </form>
            <Field label="Категория">
              <select
                value={params.get("category_id") || ""}
                onChange={(e) => update("category_id", e.target.value)}
              >
                <option value="">Все категории</option>
                {categories.data?.map((c) => (
                  <option value={c.id} key={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </Field>
            <form
              key={[
                params.get("min_price"),
                params.get("max_price"),
                params.get("min_rating"),
                params.get("attributes"),
              ].join("|")}
              onSubmit={(e) => {
                e.preventDefault();
                const v = new FormData(e.currentTarget);
                setParams((old) => {
                  const p = new URLSearchParams(old);
                  for (const key of ["min_price", "max_price", "min_rating"]) {
                    const value = String(v.get(key) || "");
                    value ? p.set(key, value) : p.delete(key);
                  }
                  const attr = String(v.get("attr") || "").trim(),
                    val = String(v.get("value") || "").trim();
                  attr && val
                    ? p.set("attributes", JSON.stringify({ [attr]: val }))
                    : p.delete("attributes");
                  p.delete("offset");
                  return p;
                });
              }}
            >
              <Field label="Цена, ₸">
                <div className="field-pair">
                  <input
                    aria-label="Цена от"
                    name="min_price"
                    type="number"
                    min="0"
                    step="0.01"
                    placeholder="От"
                    defaultValue={params.get("min_price") || ""}
                  />
                  <input
                    aria-label="Цена до"
                    name="max_price"
                    type="number"
                    min="0"
                    step="0.01"
                    placeholder="До"
                    defaultValue={params.get("max_price") || ""}
                  />
                </div>
              </Field>
              <Field label="Рейтинг от">
                <select
                  name="min_rating"
                  defaultValue={params.get("min_rating") || ""}
                >
                  <option value="">Любой рейтинг</option>
                  <option value="4">4 и выше</option>
                  <option value="3">3 и выше</option>
                  <option value="5">5 звёзд</option>
                </select>
              </Field>
              <details>
                <summary>Характеристики</summary>
                <Field label="Название">
                  <input
                    name="attr"
                    placeholder="color"
                    defaultValue={attribute[0]}
                  />
                </Field>
                <Field label="Значение">
                  <input
                    name="value"
                    placeholder="black"
                    defaultValue={attribute[1]}
                  />
                </Field>
              </details>
              <button className="secondary wide">Применить фильтры</button>
            </form>
            <button
              className="text-button"
              onClick={() => {
                setParams(showcase ? {} : { view: "all" });
                setSearch("");
                window.location.hash = "catalog";
              }}
            >
              Сбросить фильтры
            </button>
            {categories.error ? <ErrorBox error={categories.error} /> : null}
            <div className="filter-note">
              <Icon name="shield" />
              <p>
                Учебный маркетплейс.
                <br />
                Оплата проходит через тестовый банк.
              </p>
            </div>
          </aside>
          <div>
            {products.error ? (
              <ErrorBox error={products.error} retry={products.reload} />
            ) : !products.data ? (
              <Spinner />
            ) : products.data.items.length ? (
              <>
                <div className="product-grid">
                  {products.data.items.map((p) => (
                    <ProductCard key={p.id} product={p} />
                  ))}
                </div>
                <Pagination
                  offset={offset}
                  size={12}
                  more={offset + 12 < products.data.total}
                  onChange={(n) =>
                    setParams((old) => {
                      const p = new URLSearchParams(old);
                      p.set("offset", String(n));
                      return p;
                    })
                  }
                />
              </>
            ) : (
              <Empty title="Ничего не нашлось">
                Попробуйте другое название или измените фильтры.
              </Empty>
            )}
          </div>
        </div>
      </section>
    </>
  );
}
export function ProductDetail() {
  const { id } = useParams();
  const p = useLoad(
    () => request<Product>(`/products/${id}`, { public: true }),
    [id],
  );
  const reviews = useLoad(
    () => request<Review[]>(`/products/${id}/reviews`, { public: true }),
    [id],
  );
  const stock = useLoad(
    () =>
      request<{ available_quantity: number }>(`/products/${id}/availability`, {
        public: true,
      }),
    [id],
  );
  const store = useLoad(async () => {
    const product = await request<Product>(`/products/${id}`, { public: true });
    return request<{ store_name: string }>(
      `/merchants/${product.merchant_id}`,
      { public: true },
    );
  }, [id]);
  useEffect(() => {
    let live = true;
    const timer = setInterval(async () => {
      if (document.hidden) return;
      try {
        const [product, items] = await Promise.all([
          request<Product>(`/products/${id}`, { public: true }),
          request<Review[]>(`/products/${id}/reviews`, { public: true }),
        ]);
        if (live) {
          p.setData(product);
          reviews.setData(items);
        }
      } catch {
        /* Последний успешный снимок остаётся видимым. */
      }
    }, 2000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [id]);
  if (p.error) return <ErrorBox error={p.error} retry={p.reload} />;
  if (!p.data) return <Spinner />;
  const product = p.data;
  return (
    <>
      <BackToCatalog />
      <div className="product-detail">
        <div className="detail-image">
          <Picture product={product} />
        </div>
        <section>
          <div className="eyebrow">
            {store.data?.store_name || "Магазин на Рядом"}
          </div>
          <h1>{product.title}</h1>
          <div className="rating">
            <span>★</span> {product.rating_avg}{" "}
            <span className="muted">· Отзывов: {product.reviews_count}</span>
          </div>
          <p className="detail-description">
            {product.description || "Продавец пока не добавил описание."}
          </p>
          <dl className="specs">
            {Object.entries(product.attributes)
              .filter(([key]) => !["demo", "showcase"].includes(key))
              .map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
          </dl>
          <div className="purchase-box panel">
            <div>
              <strong className="large-price">{money(product.price)}</strong>
              <p className="availability">
                {stock.data
                  ? stock.data.available_quantity
                    ? `В наличии ${stock.data.available_quantity} шт.`
                    : "Нет в наличии"
                  : "Уточняем наличие"}
              </p>
            </div>
            <AddToCart
              product={product}
              available={stock.data?.available_quantity ?? null}
            />
          </div>
          <p className="small muted">
            <Icon name="truck" size={16} /> Доставка курьером или самовывоз при
            оформлении заказа
          </p>
        </section>
      </div>
      <section className="reviews-section">
        <PageHead
          title="Отзывы покупателей"
          description="Отзыв можно оставить только после доставки покупки."
        />
        {reviews.error ? (
          <ErrorBox error={reviews.error} />
        ) : !reviews.data ? (
          <Spinner />
        ) : reviews.data.length ? (
          reviews.data.map((r) => (
            <article className="review panel" key={r.id}>
              <div className="row-between">
                <strong>Покупатель</strong>
                <span className="small muted">
                  {new Date(r.created_at).toLocaleDateString("ru-RU")}
                </span>
              </div>
              <div className="stars">
                {"★".repeat(r.rating)}
                {"☆".repeat(5 - r.rating)}
              </div>
              <p>{r.comment || "Без комментария"}</p>
            </article>
          ))
        ) : (
          <Empty title="Отзывов пока нет">
            Станьте первым покупателем, который поделится впечатлением.
          </Empty>
        )}
      </section>
    </>
  );
}
