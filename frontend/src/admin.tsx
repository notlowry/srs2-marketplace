import { useState } from "react";
import { NavLink, Outlet } from "react-router";
import { date, download, post, request } from "./api";
import type { Category, Fraud, Merchant, Product, Review } from "./types";
import {
  Empty,
  ErrorBox,
  Field,
  formValues,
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
export function AdminLayout() {
  return (
    <>
      <PageHead
        eyebrow="УПРАВЛЕНИЕ ПЛАТФОРМОЙ"
        title="Панель администратора"
        description="Проверка продавцов, модерация и контроль операций."
      />
      <nav className="tabs">
        <NavLink to="/admin" end>
          Продавцы
        </NavLink>
        <NavLink to="/admin/products">Товары</NavLink>
        <NavLink to="/admin/reviews">Отзывы</NavLink>
        <NavLink to="/admin/categories">Комиссии</NavLink>
        <NavLink to="/admin/fraud">Антифрод</NavLink>
      </nav>
      <Outlet />
    </>
  );
}
type Confirm = { title: string; text: string; action: () => Promise<void> };
function Confirmation({
  value,
  onClose,
}: {
  value: Confirm;
  onClose: () => void;
}) {
  const a = useAction();
  return (
    <Modal title={value.title} onClose={onClose}>
      <p>{value.text}</p>
      {a.error ? <ErrorBox error={a.error} /> : null}
      <div className="actions">
        <button
          className="primary"
          disabled={a.busy}
          onClick={() =>
            void a.run(async () => {
              await value.action();
              onClose();
            })
          }
        >
          {a.busy ? "Выполняем…" : "Подтвердить"}
        </button>
        <button className="secondary" disabled={a.busy} onClick={onClose}>
          Отмена
        </button>
      </div>
    </Modal>
  );
}
export function AdminMerchants() {
  const [status, setStatus] = useState("pending"),
    [offset, setOffset] = useState(0),
    [confirm, setConfirm] = useState<Confirm | null>(null);
  const data = useLoad(
      () =>
        request<Merchant[]>(
          `/admin/merchants?status=${status}&limit=12&offset=${offset}`,
        ),
      [status, offset],
    ),
    a = useAction(),
    toast = useToast();
  return (
    <>
      <PageHead title="Продавцы и верификация" />
      <div className="toolbar">
        <label>
          Статус продавца{" "}
          <select
            aria-label="Статус продавца"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setOffset(0);
            }}
          >
            <option value="pending">Ожидает проверки</option>
            <option value="active">Активен</option>
            <option value="rejected">Отклонён</option>
          </select>
        </label>
        <button className="secondary" onClick={data.reload}>
          Обновить
        </button>
      </div>
      {a.error ? <ErrorBox error={a.error} /> : null}
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : data.data.length ? (
        <>
          {data.data.map((m) => (
            <section className="panel section-card" key={m.id}>
              <div className="row-between">
                <div>
                  <h3>{m.store_name}</h3>
                  <p className="small muted">
                    {m.legal_name} · {m.bin_iin}
                  </p>
                </div>
                <Status value={m.status} />
              </div>
              <div className="document-list">
                {m.documents?.length ? (
                  m.documents.map((d) => (
                    <div className="row-between document-row" key={d.id}>
                      <span>
                        {d.doc_type} <Status value={d.status} />
                      </span>
                      <button
                        className="text-button"
                        disabled={a.busy}
                        onClick={() =>
                          void a.run(() =>
                            download(
                              "/merchant/documents/" + d.id,
                              "document-" + d.id,
                            ),
                          )
                        }
                      >
                        Скачать документ
                      </button>
                    </div>
                  ))
                ) : (
                  <p className="small muted">Документы пока не загружены</p>
                )}
              </div>
              <div className="actions">
                {m.status === "pending" && (
                  <button
                    className="primary"
                    disabled={!m.documents?.length}
                    onClick={() =>
                      setConfirm({
                        title: "Одобрить продавца?",
                        text:
                          "Вы подтверждаете проверку документов магазина «" +
                          m.store_name +
                          "».",
                        action: async () => {
                          await post("/admin/merchants/" + m.id + "/approve");
                          data.reload();
                          toast("Продавец одобрен");
                        },
                      })
                    }
                  >
                    Одобрить продавца
                  </button>
                )}
                <button
                  className="text-button danger-text"
                  onClick={() =>
                    setConfirm({
                      title: "Заблокировать аккаунт продавца?",
                      text:
                        "Вход и действующие JWT владельца магазина «" +
                        m.store_name +
                        "» будут заблокированы. Обратной операции в API нет.",
                      action: async () => {
                        await request("/admin/users/" + m.user_id + "/block", {
                          method: "PATCH",
                          body: {
                            reason: "Решение администратора: " + m.store_name,
                          },
                        });
                        toast("Аккаунт продавца заблокирован");
                      },
                    })
                  }
                >
                  Заблокировать пользователя
                </button>
              </div>
            </section>
          ))}
          <Pagination
            offset={offset}
            size={12}
            more={data.data.length === 12}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="В этой очереди нет продавцов">
          Выберите другой статус или обновите список.
        </Empty>
      )}
      {confirm && (
        <Confirmation value={confirm} onClose={() => setConfirm(null)} />
      )}
    </>
  );
}
export function AdminProducts() {
  const [offset, setOffset] = useState(0),
    [confirm, setConfirm] = useState<Confirm | null>(null);
  const data = useLoad(
      () => request<Product[]>("/admin/products?limit=15&offset=" + offset),
      [offset],
    ),
    toast = useToast();
  return (
    <>
      <PageHead
        title="Модерация товаров"
        description="Блокировка убирает товар из каталога и запрещает его покупку."
      />
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : data.data.length ? (
        <>
          <div className="panel table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Товар</th>
                  <th>Цена</th>
                  <th>Статус</th>
                  <th>Модерация</th>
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
                    <td className="nowrap">{p.price} ₸</td>
                    <td>
                      <Status value={p.status} />
                    </td>
                    <td>
                      <button
                        className="text-button danger-text"
                        disabled={p.status === "blocked"}
                        onClick={() =>
                          setConfirm({
                            title: "Заблокировать товар?",
                            text:
                              "«" +
                              p.title +
                              "» станет недоступен для покупки. Обратной операции в API нет.",
                            action: async () => {
                              await request(
                                "/admin/products/" + p.id + "/block",
                                { method: "PATCH" },
                              );
                              data.reload();
                              toast("Товар заблокирован");
                            },
                          })
                        }
                      >
                        Заблокировать
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            offset={offset}
            size={15}
            more={data.data.length === 15}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="Товаров пока нет" />
      )}
      {confirm && (
        <Confirmation value={confirm} onClose={() => setConfirm(null)} />
      )}
    </>
  );
}
export function AdminReviews() {
  const [offset, setOffset] = useState(0),
    [confirm, setConfirm] = useState<Confirm | null>(null);
  const data = useLoad(
      () => request<Review[]>("/admin/reviews?limit=15&offset=" + offset),
      [offset],
    ),
    toast = useToast();
  return (
    <>
      <PageHead
        title="Модерация отзывов"
        description="Скрытые отзывы исключаются из рейтинга товара асинхронно."
      />
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : data.data.length ? (
        <>
          {data.data.map((r) => (
            <article className="review panel" key={r.id}>
              <div className="row-between">
                <span className="stars">
                  {"★".repeat(r.rating)}
                  {"☆".repeat(5 - r.rating)}
                </span>
                <Status value={r.status} />
              </div>
              <p>{r.comment || "Без комментария"}</p>
              <div className="row-between">
                <small className="muted">{date(r.created_at)}</small>
                <button
                  className="text-button danger-text"
                  disabled={r.status === "hidden"}
                  onClick={() =>
                    setConfirm({
                      title: "Скрыть отзыв?",
                      text: "Отзыв перестанет отображаться покупателям и учитываться в рейтинге.",
                      action: async () => {
                        await request("/admin/reviews/" + r.id + "/hide", {
                          method: "PATCH",
                        });
                        data.reload();
                        toast("Отзыв скрыт");
                      },
                    })
                  }
                >
                  Скрыть отзыв
                </button>
              </div>
            </article>
          ))}
          <Pagination
            offset={offset}
            size={15}
            more={data.data.length === 15}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="Отзывов пока нет" />
      )}
      {confirm && (
        <Confirmation value={confirm} onClose={() => setConfirm(null)} />
      )}
    </>
  );
}
function Commission({
  category,
  onClose,
  onSave,
}: {
  category: Category;
  onClose: () => void;
  onSave: () => void;
}) {
  const a = useAction();
  return (
    <Modal title="Комиссия категории" onClose={onClose}>
      <form
        onSubmit={(e) => {
          const v = formValues(e);
          void a.run(async () => {
            await request("/admin/categories/" + category.id + "/commission", {
              method: "PATCH",
              body: { commission_rate: v.rate },
            });
            onSave();
          });
        }}
      >
        <p>{category.name}</p>
        <Field label="Комиссия, %">
          <input
            name="rate"
            type="number"
            step="0.01"
            min="0"
            max="100"
            defaultValue={category.commission_rate}
            required
          />
        </Field>
        <p className="small muted">
          Изменение применяется к новым заказам. Снимки комиссии существующих
          заказов сохраняются.
        </p>
        {a.error ? <ErrorBox error={a.error} /> : null}
        <button className="primary" disabled={a.busy}>
          Сохранить комиссию
        </button>
      </form>
    </Modal>
  );
}
export function AdminCategories() {
  const data = useLoad(() =>
      request<Category[]>("/categories", { public: true }),
    ),
    [category, setCategory] = useState<Category | null>(null),
    toast = useToast();
  return (
    <>
      <PageHead title="Комиссии категорий" />
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : (
        <div className="panel table-wrap">
          <table>
            <thead>
              <tr>
                <th>Категория</th>
                <th>Комиссия</th>
                <th>Действия</th>
              </tr>
            </thead>
            <tbody>
              {data.data.map((c) => (
                <tr key={c.id}>
                  <td>{c.name}</td>
                  <td>{c.commission_rate}%</td>
                  <td>
                    <button
                      className="text-button"
                      onClick={() => setCategory(c)}
                    >
                      Изменить комиссию
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {category && (
        <Commission
          category={category}
          onClose={() => setCategory(null)}
          onSave={() => {
            setCategory(null);
            data.reload();
            toast("Комиссия сохранена");
          }}
        />
      )}
    </>
  );
}
export function AdminFraud() {
  const [offset, setOffset] = useState(0),
    [confirm, setConfirm] = useState<Confirm | null>(null);
  const data = useLoad(
      () => request<Fraud[]>("/admin/fraud-alerts?limit=15&offset=" + offset),
      [offset],
    ),
    toast = useToast();
  return (
    <>
      <PageHead
        title="Антифрод"
        description="Сигналы подозрительных операций и решения по ним."
        action={
          <button className="secondary" onClick={data.reload}>
            Обновить
          </button>
        }
      />
      {data.error ? (
        <ErrorBox error={data.error} retry={data.reload} />
      ) : !data.data ? (
        <Spinner />
      ) : data.data.length ? (
        <>
          {data.data.map((f) => (
            <article className="panel section-card" key={f.id}>
              <div className="row-between">
                <h3>{f.rule}</h3>
                <Status value={f.status} />
              </div>
              <p className="small muted">
                Риск: {f.score} · {date(f.created_at)}
              </p>
              <div className="actions">
                {["resolved", "blocked"].map((status) => (
                  <button
                    className={
                      status === "blocked" ? "secondary danger-text" : "primary"
                    }
                    disabled={f.status !== "open"}
                    key={status}
                    onClick={() =>
                      setConfirm({
                        title:
                          status === "resolved"
                            ? "Отметить как рассмотренное?"
                            : "Заблокировать подозрительную операцию?",
                        text:
                          status === "resolved"
                            ? "Сигнал будет отмечен как рассмотренный."
                            : "Незавершённый платёж будет заблокирован, резерв заказа освобождён. Позднее подтверждение банка вызовет возврат.",
                        action: async () => {
                          await request("/admin/fraud-alerts/" + f.id, {
                            method: "PATCH",
                            body: { status },
                          });
                          data.reload();
                          toast("Решение по сигналу сохранено");
                        },
                      })
                    }
                  >
                    {status === "resolved"
                      ? "Рассмотрено"
                      : "Блокировать операцию"}
                  </button>
                ))}
                {f.user_id && (
                  <button
                    className="text-button danger-text"
                    onClick={() =>
                      setConfirm({
                        title: "Заблокировать пользователя?",
                        text: "Покупатель этой операции потеряет доступ, включая ранее выданные JWT. Обратной операции в API нет.",
                        action: async () => {
                          await request(
                            "/admin/users/" + f.user_id + "/block",
                            {
                              method: "PATCH",
                              body: {
                                reason: "Подозрительная операция: " + f.rule,
                              },
                            },
                          );
                          toast("Пользователь заблокирован");
                        },
                      })
                    }
                  >
                    Блокировать пользователя
                  </button>
                )}
              </div>
            </article>
          ))}
          <Pagination
            offset={offset}
            size={15}
            more={data.data.length === 15}
            onChange={setOffset}
          />
        </>
      ) : (
        <Empty title="Подозрительных операций нет">
          Новые сигналы будут отображаться в этом разделе.
        </Empty>
      )}
      {confirm && (
        <Confirmation value={confirm} onClose={() => setConfirm(null)} />
      )}
    </>
  );
}
