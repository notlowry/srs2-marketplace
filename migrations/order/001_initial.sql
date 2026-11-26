-- Сгенерировано scripts/generate_schema.py; исходные колонки сохранены.
CREATE TYPE item_status AS ENUM ('pending','paid','assembling','shipped','delivered','cancelled','refunded');
CREATE TYPE order_status AS ENUM ('pending','paid','assembling','shipped','delivered','failed','cancelled','refunded');
CREATE TABLE carts(
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL UNIQUE,
  updated_at timestamptz NOT NULL
);
CREATE INDEX carts_user_id_idx ON carts(user_id);
CREATE TABLE cart_items(
  id uuid PRIMARY KEY,
  cart_id uuid NOT NULL REFERENCES carts(id),
  product_id uuid NOT NULL,
  quantity int NOT NULL,
  CONSTRAINT chk_cart_qty CHECK(quantity > 0),
  UNIQUE(cart_id, product_id)
);
CREATE INDEX cart_items_cart_id_idx ON cart_items(cart_id);
CREATE INDEX cart_items_product_id_idx ON cart_items(product_id);
CREATE TABLE order_registry(id uuid PRIMARY KEY, created_at timestamptz NOT NULL, customer_id uuid NOT NULL, idempotency_key varchar NOT NULL, UNIQUE(id,created_at));
CREATE TABLE orders(
  id uuid NOT NULL,
  customer_id uuid NOT NULL,
  total_amount decimal(12,2) NOT NULL,
  currency varchar(3) NOT NULL,
  status order_status NOT NULL,
  delivery_method varchar NOT NULL,
  shipping_address jsonb NOT NULL,
  idempotency_key varchar NOT NULL,
  created_at timestamptz NOT NULL,
  updated_at timestamptz,
  PRIMARY KEY(id,created_at),
  FOREIGN KEY(id,created_at) REFERENCES order_registry(id,created_at)
) PARTITION BY RANGE(created_at);

CREATE FUNCTION register_orders() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
 INSERT INTO order_registry(id,created_at,customer_id,idempotency_key) VALUES(NEW.id,NEW.created_at,NEW.customer_id,NEW.idempotency_key); RETURN NEW; END $$;
CREATE TRIGGER register_uuid BEFORE INSERT ON orders FOR EACH ROW EXECUTE FUNCTION register_orders();
CREATE FUNCTION verify_order_registry() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM orders WHERE id=NEW.id AND created_at=NEW.created_at) THEN RAISE EXCEPTION 'registry without row'; END IF; RETURN NEW; END $$;
CREATE CONSTRAINT TRIGGER verify_registry AFTER INSERT ON order_registry DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION verify_order_registry();

CREATE INDEX orders_customer_id_idx ON orders(customer_id);
CREATE INDEX orders_status_idx ON orders(status);
CREATE INDEX orders_created_at_idx ON orders(created_at);
CREATE TABLE order_items(
  id uuid PRIMARY KEY,
  order_id uuid NOT NULL REFERENCES order_registry(id),
  product_id uuid NOT NULL,
  merchant_id uuid NOT NULL,
  product_title varchar NOT NULL,
  quantity int NOT NULL,
  price_at_purchase decimal(12,2) NOT NULL,
  commission_rate decimal(5,2) NOT NULL,
  item_status item_status NOT NULL,
  CONSTRAINT chk_qty CHECK(quantity > 0)
);
CREATE INDEX order_items_order_id_idx ON order_items(order_id);
CREATE INDEX order_items_product_id_idx ON order_items(product_id);
CREATE INDEX order_items_merchant_id_idx ON order_items(merchant_id);
CREATE TABLE order_status_history(
  id uuid PRIMARY KEY,
  order_id uuid NOT NULL REFERENCES order_registry(id),
  status order_status NOT NULL,
  changed_by uuid,
  comment varchar,
  changed_at timestamptz NOT NULL
);
CREATE INDEX order_status_history_order_id_idx ON order_status_history(order_id);
CREATE INDEX order_status_history_status_idx ON order_status_history(status);
CREATE TABLE outbox_events(
  id uuid PRIMARY KEY,
  aggregate_id uuid NOT NULL,
  event_type varchar NOT NULL,
  payload jsonb NOT NULL,
  published boolean NOT NULL,
  created_at timestamptz NOT NULL
);
CREATE INDEX outbox_events_aggregate_id_idx ON outbox_events(aggregate_id);
CREATE INDEX outbox_events_created_at_idx ON outbox_events(created_at);
CREATE TABLE processed_events(
  event_id uuid PRIMARY KEY,
  processed_at timestamptz NOT NULL
);
CREATE INDEX processed_events_event_id_idx ON processed_events(event_id);
CREATE INDEX outbox_unpublished ON outbox_events(created_at) WHERE NOT published;

CREATE UNIQUE INDEX uq_order_key ON order_registry(customer_id,idempotency_key);
CREATE TABLE checkout_sagas(id uuid PRIMARY KEY, customer_id uuid NOT NULL, idempotency_key varchar NOT NULL, fingerprint varchar NOT NULL, state varchar NOT NULL, payload jsonb NOT NULL, response jsonb, updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(customer_id,idempotency_key));
CREATE TABLE shipments(id uuid PRIMARY KEY, order_id uuid NOT NULL REFERENCES order_registry(id), merchant_id uuid NOT NULL, status varchar NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(order_id,merchant_id));
CREATE TABLE delivery_callbacks(id varchar PRIMARY KEY, created_at timestamptz NOT NULL DEFAULT now());
