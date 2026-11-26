-- Сгенерировано scripts/generate_schema.py; исходные колонки сохранены.
CREATE TYPE doc_status AS ENUM ('pending','approved','rejected');
CREATE TYPE merchant_status AS ENUM ('pending','active','rejected');
CREATE TABLE merchants(
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL UNIQUE,
  store_name varchar NOT NULL,
  legal_name varchar NOT NULL,
  bin_iin varchar NOT NULL UNIQUE,
  status merchant_status NOT NULL,
  verified_by uuid,
  verified_at timestamptz,
  created_at timestamptz NOT NULL
);
CREATE INDEX merchants_user_id_idx ON merchants(user_id);
CREATE INDEX merchants_status_idx ON merchants(status);
CREATE INDEX merchants_created_at_idx ON merchants(created_at);
CREATE TABLE merchant_documents(
  id uuid PRIMARY KEY,
  merchant_id uuid NOT NULL REFERENCES merchants(id),
  doc_type varchar NOT NULL,
  file_url varchar NOT NULL,
  status doc_status NOT NULL,
  reviewed_by uuid,
  created_at timestamptz NOT NULL
);
CREATE INDEX merchant_documents_merchant_id_idx ON merchant_documents(merchant_id);
CREATE INDEX merchant_documents_status_idx ON merchant_documents(status);
CREATE INDEX merchant_documents_created_at_idx ON merchant_documents(created_at);
CREATE TABLE merchant_webhooks(
  id uuid PRIMARY KEY,
  merchant_id uuid NOT NULL REFERENCES merchants(id),
  url varchar NOT NULL,
  secret_encrypted varchar NOT NULL,
  is_active boolean NOT NULL,
  created_at timestamptz NOT NULL
);
CREATE INDEX merchant_webhooks_merchant_id_idx ON merchant_webhooks(merchant_id);
CREATE INDEX merchant_webhooks_created_at_idx ON merchant_webhooks(created_at);
CREATE TABLE outbox_events(id uuid PRIMARY KEY, aggregate_id uuid NOT NULL, event_type varchar NOT NULL, payload jsonb NOT NULL, published boolean NOT NULL, created_at timestamptz NOT NULL);
CREATE INDEX outbox_unpublished ON outbox_events(created_at) WHERE NOT published;
