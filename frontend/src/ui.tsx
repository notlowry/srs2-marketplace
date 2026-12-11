import {
  createContext,
  cloneElement,
  isValidElement,
  useId,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
  type FormEvent,
  type ReactElement,
} from "react";
import { Link } from "react-router";
import { ApiError } from "./api";
export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const paths: Record<string, ReactNode> = {
    search: (
      <>
        <circle cx="10.8" cy="10.8" r="6.8" />
        <path d="m16 16 4.5 4.5" />
      </>
    ),
    bag: (
      <>
        <path d="M5 7h14l1 14H4L5 7Z" />
        <path d="M8 8V6a4 4 0 0 1 8 0v2" />
      </>
    ),
    user: (
      <>
        <circle cx="12" cy="8" r="4" />
        <path d="M4 22v-2a8 8 0 0 1 16 0v2" />
      </>
    ),
    arrow: <path d="M4 12h16m-6-6 6 6-6 6" />,
    box: (
      <>
        <path d="m12 2 10 5-10 5L2 7l10-5Zm10 5v10l-10 5-10-5V7m10 5v10M7 4.5l10 5" />
      </>
    ),
    check: <path d="m5 12 4 4L20 5" />,
    close: <path d="m6 6 12 12M6 18 18 6" />,
    plus: <path d="M12 4v16M4 12h16" />,
    shield: (
      <>
        <path d="m12 2 9 4v6c0 5-9 10-9 10S3 17 3 12V6l9-4Z" />
        <path d="m8 12 3 3 5-6" />
      </>
    ),
    truck: (
      <>
        <path d="M2 4h12v13H2Zm12 5h5l3 4v4h-8" />
        <circle cx="6" cy="18" r="2" />
        <circle cx="18" cy="18" r="2" />
      </>
    ),
    grid: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </>
    ),
  };
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name] || paths.box}
    </svg>
  );
}
export const labels: Record<string, string> = {
  pending: "Ожидает",
  paid: "Оплачен",
  assembling: "Собирается",
  shipped: "В доставке",
  delivered: "Доставлен",
  failed: "Не выполнен",
  cancelled: "Отменён",
  refunded: "Возврат",
  requires_action: "Ожидает 3DS",
  succeeded: "Выполнен",
  blocked: "Заблокирован",
  active: "Активен",
  draft: "Черновик",
  archived: "В архиве",
  visible: "Опубликован",
  hidden: "Скрыт",
  approved: "Одобрен",
  rejected: "Отклонён",
  open: "Открыт",
  resolved: "Рассмотрен",
  posted: "Проведена",
  processing: "Обрабатывается",
  gross: "Продажа",
  commission: "Комиссия",
  refund: "Возврат",
  payout: "Выплата",
  payout_reversal: "Отмена выплаты",
};
export const Status = ({ value }: { value: string }) => (
  <span className={`status status-${value}`}>{labels[value] || value}</span>
);
export const Spinner = () => (
  <div className="loading" role="status">
    <span className="spinner" /> Загружаем данные…
  </div>
);
export function ErrorBox({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  return (
    <div className="error-box" role="alert">
      <strong>{error instanceof Error ? error.message : String(error)}</strong>
      {error instanceof ApiError && error.trace && (
        <small>Код обращения: {error.trace}</small>
      )}
      {retry && (
        <button className="text-button" onClick={retry}>
          Повторить
        </button>
      )}
    </div>
  );
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty">
      <span className="empty-icon">
        <Icon name="box" size={32} />
      </span>
      <h3>{title}</h3>
      <div className="muted">{children}</div>
    </div>
  );
}
const ToastContext = createContext<(message: string) => void>(() => {});
export function ToastProvider({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (message) {
      const id = setTimeout(() => setMessage(""), 4500);
      return () => clearTimeout(id);
    }
  }, [message]);
  return (
    <ToastContext value={setMessage}>
      {children}
      {message && (
        <div className="toast" role="status">
          <Icon name="check" />
          {message}
          <button
            aria-label="Закрыть уведомление"
            onClick={() => setMessage("")}
          >
            <Icon name="close" size={16} />
          </button>
        </div>
      )}
    </ToastContext>
  );
}
export const useToast = () => useContext(ToastContext);
export function useAction() {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState<unknown>(null);
  const lock = useRef(false);
  async function run(fn: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e);
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  return { busy, error, run, setError };
}
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null),
    [error, setError] = useState<unknown>(null),
    [version, setVersion] = useState(0);
  useEffect(() => {
    let live = true;
    setError(null);
    setData(null);
    fn()
      .then((v) => {
        if (live) setData(v);
      })
      .catch((e) => {
        if (live) setError(e);
      });
    return () => {
      live = false;
    };
  }, [...deps, version]);
  return { data, error, reload: () => setVersion((v) => v + 1), setData };
}
export function Field({
  label,
  children,
  hint,
}: {
  label: string;
  children: ReactNode;
  hint?: string;
}) {
  const id = useId();
  const control =
    isValidElement(children) &&
    typeof children.type === "string" &&
    ["input", "select", "textarea"].includes(children.type)
      ? cloneElement(
          children as ReactElement<{
            "aria-labelledby"?: string;
            "aria-describedby"?: string;
          }>,
          {
            "aria-labelledby": id,
            "aria-describedby": hint ? id + "-hint" : undefined,
          },
        )
      : children;
  return (
    <label className="field">
      <span id={id}>{label}</span>
      {control}
      {hint && <small id={id + "-hint"}>{hint}</small>}
    </label>
  );
}
export const formValues = (e: FormEvent<HTMLFormElement>) => {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget).entries()) as Record<
    string,
    string
  >;
};
export function Modal({
  title,
  children,
  onClose,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
    return () => {
      ref.current?.close();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      className="modal"
      onCancel={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
    >
      <div className="modal-heading">
        <h2>{title}</h2>
        <button
          className="icon-button"
          aria-label="Закрыть окно"
          onClick={onClose}
        >
          <Icon name="close" />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function PageHead({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-head">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {description && <p className="muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}
export function Pagination({
  offset,
  size,
  more,
  onChange,
}: {
  offset: number;
  size: number;
  more: boolean;
  onChange: (offset: number) => void;
}) {
  return (
    <div className="pagination">
      <button
        className="secondary"
        disabled={!offset}
        onClick={() => onChange(Math.max(0, offset - size))}
      >
        Назад
      </button>
      <span>Страница {Math.floor(offset / size) + 1}</span>
      <button
        className="secondary"
        disabled={!more}
        onClick={() => onChange(offset + size)}
      >
        Далее
      </button>
    </div>
  );
}
export function Picture({
  product,
  className = "",
}: {
  product: { title: string; category_id: number; images: { url: string }[] };
  className?: string;
}) {
  const allowed = product.images.filter((i) => i.url.startsWith("/images/"));
  const fallback =
    product.category_id === 2 ? "/images/lamp.svg" : "/images/headphones.svg";
  return (
    <img
      className={className}
      src={allowed[0]?.url || fallback}
      alt={product.title}
      loading="lazy"
      onError={(e) => {
        e.currentTarget.src = fallback;
        e.currentTarget.onerror = null;
      }}
    />
  );
}
export const BackToCatalog = () => (
  <Link to="/" className="back-link">
    ← В каталог
  </Link>
);
