import { useState, useSyncExternalStore } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";
import { auth, post } from "./api";
import type { Role, Session } from "./types";
import { ErrorBox, Field, formValues, Icon, useAction, PageHead } from "./ui";
export const useSession = () => useSyncExternalStore(auth.subscribe, auth.get);
export function RequireRole({
  role,
  children,
}: {
  role: Role;
  children: React.ReactNode;
}) {
  const session = useSession(),
    location = useLocation();
  if (!session)
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  if (session.user.role !== role)
    return (
      <div className="narrow">
        <PageHead
          title="Раздел недоступен"
          description="Этот раздел предназначен для другой роли."
        />
        <Link className="button" to="/">
          Перейти в каталог
        </Link>
      </div>
    );
  return children;
}
export function Login() {
  const [register, setRegister] = useState(false),
    [role, setRole] = useState<Role>("customer"),
    [email, setEmail] = useState("");
  const a = useAction(),
    navigate = useNavigate(),
    location = useLocation();
  const session = useSession();
  if (session)
    return (
      <Navigate
        to={
          session.user.role === "merchant"
            ? "/seller"
            : session.user.role === "admin"
              ? "/admin"
              : "/"
        }
        replace
      />
    );
  return (
    <div className="auth-layout">
      <aside className="auth-story">
        <div className="eyebrow">РЯДОМ · МАРКЕТПЛЕЙС</div>
        <h1>
          Всё для повседневной жизни.
          <br />
          <span>В одном месте.</span>
        </h1>
        <img src="/images/auth.svg" alt="Покупки для дома" />
        <p>Техника и вещи для дома от независимых магазинов.</p>
        <div className="auth-note">
          <Icon name="shield" /> Учебный проект СРС2 · только тестовые платежи
        </div>
      </aside>
      <section className="auth-form panel">
        <div className="eyebrow">ЛИЧНЫЙ КАБИНЕТ</div>
        <h2>{register ? "Создать аккаунт" : "С возвращением"}</h2>
        <p className="muted">
          {register
            ? "Покупайте или откройте свой магазин."
            : "Войдите, чтобы продолжить покупки."}
        </p>
        <form
          onSubmit={(e) => {
            const v = formValues(e);
            void a.run(async () => {
              if (register) {
                await post("/auth/register", { ...v, role });
              }
              const s = await post<Session>("/auth/login", {
                email: v.email,
                password: v.password,
              });
              auth.set(s);
              navigate(
                location.state?.from ||
                  (s.user.role === "merchant"
                    ? "/seller"
                    : s.user.role === "admin"
                      ? "/admin"
                      : "/"),
                { replace: true },
              );
            });
          }}
        >
          <Field label="Электронная почта">
            <input
              name="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </Field>
          <Field label="Пароль">
            <input
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              minLength={register ? 10 : 1}
              maxLength={128}
              required
              placeholder={register ? "Минимум 10 символов" : "Введите пароль"}
            />
          </Field>
          {register && (
            <>
              <Field label="Тип аккаунта">
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as Role)}
                >
                  <option value="customer">Покупатель</option>
                  <option value="merchant">Продавец</option>
                </select>
              </Field>
              {role === "merchant" && (
                <>
                  <Field label="Название магазина">
                    <input name="store_name" required maxLength={200} />
                  </Field>
                  <Field label="Юридическое название">
                    <input name="legal_name" required maxLength={200} />
                  </Field>
                  <Field label="Учебный БИН / ИИН">
                    <input
                      name="bin_iin"
                      required
                      minLength={5}
                      maxLength={50}
                    />
                  </Field>
                </>
              )}
            </>
          )}
          {a.error ? <ErrorBox error={a.error} /> : null}
          <button className="primary wide" disabled={a.busy}>
            {a.busy ? "Подождите…" : register ? "Зарегистрироваться" : "Войти"}
          </button>
        </form>
        <p className="auth-switch">
          {register ? "Уже есть аккаунт?" : "Впервые здесь?"}{" "}
          <button
            className="text-button"
            onClick={() => {
              setRegister(!register);
              a.setError(null);
            }}
          >
            {register ? "Войти" : "Зарегистрироваться"}
          </button>
        </p>
        <Link className="demo-link" to="/demo">
          Демонстрационные аккаунты <Icon name="arrow" size={16} />
        </Link>
      </section>
    </div>
  );
}
