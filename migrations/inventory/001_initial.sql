-- Сгенерировано scripts/generate_schema.py; исходные колонки сохранены.
CREATE TYPE reservation_status AS ENUM ('reserved','confirmed','expired','released');
CREATE TABLE inventory(
  id uuid PRIMARY KEY,
  product_id uuid NOT NULL UNIQUE,
  stock_quantity int NOT NULL,
  reserved_quantity int NOT NULL,
  updated_at timestamptz NOT NULL,
  CONSTRAINT chk_stock CHECK(stock_quantity >= 0 AND reserved_quantity >= 0 AND reserved_quantity <= stock_quantity)
);
CREATE INDEX inventory_product_id_idx ON inventory(product_id);
CREATE TABLE inventory_reservations(
  id uuid PRIMARY KEY,
  inventory_id uuid NOT NULL REFERENCES inventory(id),
  order_id uuid NOT NULL,
  quantity int NOT NULL,
  status reservation_status NOT NULL,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL,
  CHECK(quantity > 0),
  UNIQUE(order_id, inventory_id)
);
CREATE INDEX inventory_reservations_inventory_id_idx ON inventory_reservations(inventory_id);
CREATE INDEX inventory_reservations_order_id_idx ON inventory_reservations(order_id);
CREATE INDEX inventory_reservations_status_idx ON inventory_reservations(status);
CREATE INDEX inventory_reservations_expires_at_idx ON inventory_reservations(expires_at);
CREATE INDEX inventory_reservations_created_at_idx ON inventory_reservations(created_at);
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
CREATE TABLE processed_events(event_id uuid PRIMARY KEY, processed_at timestamptz NOT NULL);
CREATE INDEX outbox_unpublished ON outbox_events(created_at) WHERE NOT published;
