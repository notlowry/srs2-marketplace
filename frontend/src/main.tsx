import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Link,
  NavLink,
  Outlet,
  Route,
  Routes,
  useLocation,
} from "react-router";
import { auth, request } from "./api";
import { Login, RequireRole, useSession } from "./auth";
import { Catalog, ProductDetail } from "./catalog";
import { Addresses, Basket, Checkout, OrderDetail, Orders } from "./customer";
import {
  Finance,
  SellerLayout,
  SellerOrders,
  SellerProducts,
  SellerSettings,
} from "./seller";
import {
  AdminCategories,
  AdminFraud,
  AdminLayout,
  AdminMerchants,
  AdminProducts,
  AdminReviews,
} from "./admin";
import { Icon, PageHead, ToastProvider } from "./ui";
import type { Cart } from "./types";
import "./styles.css";
function Layout() {
  const s = useSession(),
    location = useLocation();
  const [count, setCount] = useState(0);
  useEffect(() => {
    let live = true;
    const update = () => {
      if (s?.user.role === "customer")
        void request<Cart>("/cart")
          .then((c) => {
            if (live) setCount(c.items.reduce((n, i) => n + i.quantity, 0));
          })
          .catch(() => {
            if (live) setCount(0);
          });
      else setCount(0);
    };
    update();
    window.addEventListener("cart-change", update);
    return () => {
      live = false;
      window.removeEventListener("cart-change", update);
    };
  }, [s?.user.id, location.pathname]);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);
  return (
    <>
      <div className="topbar">
        <div className="container">
          <span>Учебный маркетплейс · СРС2</span>
          <Link to="/demo">
            Как показать проект <span>↗</span>
          </Link>
        </div>
      </div>
      <header className="site-header">
        <div className="container header-inner">
          <Link to="/" className="brand" aria-label="Рядом — главная">
            <img src="/images/mark.svg" alt="" />
            <span>
              рядом<span className="brand-dot">.</span>
            </span>
          </Link>
          <NavLink className="catalog-link" to="/">
            <Icon name="grid" size={18} />
            Каталог
          </NavLink>
          <div className="header-space" />
          <nav className="account-nav">
            {s?.user.role === "customer" && (
              <>
                <NavLink to="/orders">Заказы</NavLink>
                <NavLink to="/addresses">Адреса</NavLink>
                <NavLink to="/cart" className="cart-link">
                  <Icon name="bag" />
                  <span>Корзина</span>
                  {count > 0 && <b>{count}</b>}
                </NavLink>
              </>
            )}
            {s?.user.role === "merchant" && (
              <NavLink to="/seller">Мой магазин</NavLink>
            )}
            {s?.user.role === "admin" && (
              <NavLink to="/admin">Администрирование</NavLink>
            )}
            {s ? (
              <div className="account-menu">
                <span className="avatar">{s.user.email[0].toUpperCase()}</span>
                <div>
                  <small>{s.user.email}</small>
                  <button
                    className="text-button"
                    onClick={() => auth.set(null)}
                  >
                    Выйти
                  </button>
                </div>
              </div>
            ) : (
              <NavLink to="/login" className="login-link">
                <Icon name="user" size={18} /> Войти
              </NavLink>
            )}
          </nav>
        </div>
      </header>
      <main className="container main-content">
        <Outlet />
      </main>
      <footer className="site-footer">
        <div className="container">
          <Link className="brand footer-brand" to="/">
            рядом.
          </Link>
          <span>
            Учебный проект СРС2 · 2026
            <br />
            <small>Реальные микросервисы. Только тестовые платежи.</small>
          </span>
          <div>
            <a href="/docs" target="_blank" rel="noreferrer">
              Swagger API ↗
            </a>
            <Link to="/demo">Помощь с демонстрацией</Link>
          </div>
        </div>
      </footer>
    </>
  );
}
function Demo() {
  return (
    <div className="demo-page">
      <PageHead
        eyebrow="ПОДГОТОВКА К ЗАЩИТЕ"
        title="Маркетплейс за 7 минут"
        description="Все аккаунты и платежи здесь учебные. Смена роли требует обычного входа."
      />
      <div className="panel section-card">
        <h2>Демонстрационные аккаунты</h2>
        <p>
          Общий учебный пароль: <code>Demo-Password-2026!</code>
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Роль</th>
                <th>Email</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {[
                ["Покупатель", "customer"],
                ["Продавец", "merchant"],
                ["Второй продавец", "merchant2"],
                ["Продавец до KYC", "pending"],
                ["Администратор", "admin"],
              ].map(([label, name]) => (
                <tr key={name}>
                  <td>{label}</td>
                  <td>{name}@demo.local</td>
                  <td>
                    <Link to="/login">Страница входа →</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="two-columns">
        <section className="panel section-card">
          <h2>1. Покупатель · 3 минуты</h2>
          <ol className="demo-steps">
            <li>Войдите как customer@demo.local.</li>
            <li>
              В каталоге найдите «Наушники Quiet». Откройте товар и нажмите «В
              корзину».
            </li>
            <li>
              Откройте корзину → «Оформить заказ». Выберите адрес или добавьте
              учебный.
            </li>
            <li>Нажмите «Создать заказ» → «Перейти к оплате».</li>
            <li>
              Оставьте «Тестовая карта · успешная оплата» → «Подтвердить
              тестовую оплату».
            </li>
            <li>Дождитесь статуса «Оплачен». Покажите историю заказа.</li>
          </ol>
        </section>
        <section className="panel section-card">
          <h2>2. Продавец · 2 минуты</h2>
          <ol className="demo-steps">
            <li>Выйдите и войдите как merchant@demo.local.</li>
            <li>Откройте «Мой магазин» → «Заказы».</li>
            <li>
              У нужного заказа нажмите «Подтвердить сборку» → «Передать в
              доставку».
            </li>
            <li>
              Нажмите «Демо: подтвердить доставку» — вызывается настоящая
              учебная логистика.
            </li>
            <li>
              Покажите товары, остатки и раздел «Финансы» с экспортом CSV.
            </li>
          </ol>
        </section>
        <section className="panel section-card">
          <h2>3. Администратор · 1 минута</h2>
          <ol className="demo-steps">
            <li>Выйдите и войдите как admin@demo.local.</li>
            <li>
              Покажите продавцов, проверку документов, модерацию товаров и
              отзывов.
            </li>
            <li>Откройте комиссии категорий и антифрод.</li>
            <li>
              Не блокируйте основные demo-аккаунты: изменения сохраняются.
            </li>
          </ol>
        </section>
        <section className="panel section-card">
          <h2>4. Архитектура · 1 минута</h2>
          <p>
            Браузер общается только с HTTPS Gateway. Внутри работают отдельные
            gRPC-сервисы, семь PostgreSQL БД, Kafka, Redis, Elasticsearch и
            MongoDB.
          </p>
          <p>
            Покупка использует Saga и резерв склада, оплата — 3DS и подписанный
            callback. Повторы защищены ключами идемпотентности.
          </p>
          <a
            className="text-button"
            href="/docs"
            target="_blank"
            rel="noreferrer"
          >
            Открыть Swagger ↗
          </a>
        </section>
      </div>
      <div className="notice">
        <strong>Если что-то не получилось</strong>
        <p>
          Обновите страницу. При истечении сессии войдите заново. Для товара без
          остатка выберите другой. При отказе банка создайте новый заказ. Для
          проверки серверов: <code>docker compose ps</code>. Подробная
          инструкция — DEMO_GUIDE.md в корне проекта.
        </p>
      </div>
    </div>
  );
}
function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Catalog />} />
            <Route path="products/:id" element={<ProductDetail />} />
            <Route path="login" element={<Login />} />
            <Route path="demo" element={<Demo />} />
            <Route
              path="cart"
              element={
                <RequireRole role="customer">
                  <Basket />
                </RequireRole>
              }
            />
            <Route
              path="checkout"
              element={
                <RequireRole role="customer">
                  <Checkout />
                </RequireRole>
              }
            />
            <Route
              path="orders"
              element={
                <RequireRole role="customer">
                  <Orders />
                </RequireRole>
              }
            />
            <Route
              path="orders/:id"
              element={
                <RequireRole role="customer">
                  <OrderDetail />
                </RequireRole>
              }
            />
            <Route
              path="addresses"
              element={
                <RequireRole role="customer">
                  <Addresses />
                </RequireRole>
              }
            />
            <Route
              path="seller"
              element={
                <RequireRole role="merchant">
                  <SellerLayout />
                </RequireRole>
              }
            >
              <Route index element={<SellerProducts />} />
              <Route path="orders" element={<SellerOrders />} />
              <Route path="finance" element={<Finance />} />
              <Route path="settings" element={<SellerSettings />} />
            </Route>
            <Route
              path="admin"
              element={
                <RequireRole role="admin">
                  <AdminLayout />
                </RequireRole>
              }
            >
              <Route index element={<AdminMerchants />} />
              <Route path="products" element={<AdminProducts />} />
              <Route path="reviews" element={<AdminReviews />} />
              <Route path="categories" element={<AdminCategories />} />
              <Route path="fraud" element={<AdminFraud />} />
            </Route>
            <Route
              path="*"
              element={
                <div className="empty">
                  <h1>Страница не найдена</h1>
                  <Link className="button primary" to="/">
                    В каталог
                  </Link>
                </div>
              }
            />
          </Route>
        </Routes>
      </ToastProvider>
    </BrowserRouter>
  );
}
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
