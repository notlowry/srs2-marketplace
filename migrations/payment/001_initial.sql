-- Сгенерировано scripts/generate_schema.py; исходные колонки сохранены.
CREATE TYPE alert_status AS ENUM ('open','resolved','blocked');
CREATE TYPE payment_status AS ENUM ('pending','requires_action','succeeded','failed','refunded','blocked');
CREATE TYPE payout_status AS ENUM ('pending','processing','succeeded','failed');
CREATE TYPE txn_status AS ENUM ('posted','pending','failed');
CREATE TYPE txn_type AS ENUM ('gross','commission','refund','payout','payout_reversal');
CREATE TABLE payments(
  id uuid PRIMARY KEY,
  order_id uuid NOT NULL,
  amount decimal(12,2) NOT NULL,
  currency varchar(3) NOT NULL,
  status payment_status NOT NULL,
  card_token varchar,
  card_last4 varchar(4),
  idempotency_key varchar NOT NULL UNIQUE,
  acquirer_rrn varchar UNIQUE,
  failure_reason varchar,
  created_at timestamptz NOT NULL,
  updated_at timestamptz,
  CHECK(amount > 0)
);
CREATE INDEX payments_order_id_idx ON payments(order_id);
CREATE INDEX payments_status_idx ON payments(status);
CREATE INDEX payments_created_at_idx ON payments(created_at);
CREATE TABLE merchant_transactions(
  id uuid PRIMARY KEY,
  merchant_id uuid NOT NULL,
  payment_id uuid REFERENCES payments(id),
  order_item_id uuid,
  type txn_type NOT NULL,
  amount decimal(12,2) NOT NULL,
  status txn_status NOT NULL,
  created_at timestamptz NOT NULL
);
CREATE INDEX merchant_transactions_merchant_id_idx ON merchant_transactions(merchant_id);
CREATE INDEX merchant_transactions_payment_id_idx ON merchant_transactions(payment_id);
CREATE INDEX merchant_transactions_order_item_id_idx ON merchant_transactions(order_item_id);
CREATE INDEX merchant_transactions_status_idx ON merchant_transactions(status);
CREATE INDEX merchant_transactions_created_at_idx ON merchant_transactions(created_at);
CREATE TABLE payouts(
  id uuid PRIMARY KEY,
  merchant_id uuid NOT NULL,
  amount decimal(12,2) NOT NULL,
  iban_masked varchar NOT NULL,
  status payout_status NOT NULL,
  requested_at timestamptz NOT NULL,
  processed_at timestamptz,
  CHECK(amount > 0)
);
CREATE INDEX payouts_merchant_id_idx ON payouts(merchant_id);
CREATE INDEX payouts_status_idx ON payouts(status);
CREATE TABLE fraud_alerts(
  id uuid PRIMARY KEY,
  payment_id uuid REFERENCES payments(id),
  user_id uuid,
  rule varchar NOT NULL,
  score int NOT NULL,
  status alert_status NOT NULL,
  resolved_by uuid,
  created_at timestamptz NOT NULL
);
CREATE INDEX fraud_alerts_payment_id_idx ON fraud_alerts(payment_id);
CREATE INDEX fraud_alerts_user_id_idx ON fraud_alerts(user_id);
CREATE INDEX fraud_alerts_status_idx ON fraud_alerts(status);
CREATE INDEX fraud_alerts_created_at_idx ON fraud_alerts(created_at);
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

CREATE UNIQUE INDEX uq_payment_succeeded ON payments(order_id) WHERE status='succeeded';
CREATE UNIQUE INDEX uq_active_intent ON payments(order_id) WHERE status IN ('pending','requires_action');
CREATE UNIQUE INDEX uq_ledger ON merchant_transactions(payment_id,order_item_id,type) WHERE payment_id IS NOT NULL;
CREATE INDEX ledger_merchant_date_status ON merchant_transactions(merchant_id,created_at,status);
CREATE TABLE payment_requests(actor_id uuid NOT NULL, request_key varchar NOT NULL, fingerprint varchar NOT NULL, payment_id uuid NOT NULL REFERENCES payments(id), PRIMARY KEY(actor_id, request_key));
CREATE TABLE payment_callbacks(id varchar PRIMARY KEY, payload jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE payment_snapshots(payment_id uuid PRIMARY KEY REFERENCES payments(id), customer_id uuid NOT NULL, items jsonb NOT NULL);
CREATE TABLE payout_requests(payout_id uuid PRIMARY KEY REFERENCES payouts(id), merchant_id uuid NOT NULL, request_key varchar NOT NULL, fingerprint varchar NOT NULL, iban_encrypted varchar NOT NULL, UNIQUE(merchant_id, request_key));
