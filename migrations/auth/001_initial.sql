-- Сгенерировано scripts/generate_schema.py; исходные колонки сохранены.
CREATE TYPE user_role AS ENUM ('customer','merchant','admin');
CREATE TYPE user_status AS ENUM ('active','provisioning','blocked');
CREATE TABLE users(
  id uuid PRIMARY KEY,
  email varchar NOT NULL UNIQUE,
  password_hash varchar NOT NULL,
  role user_role NOT NULL,
  status user_status NOT NULL,
  blocked_reason varchar,
  created_at timestamptz NOT NULL,
  updated_at timestamptz
);
CREATE INDEX users_status_idx ON users(status);
CREATE INDEX users_created_at_idx ON users(created_at);
CREATE TABLE user_addresses(
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users(id),
  city varchar NOT NULL,
  street varchar NOT NULL,
  house varchar NOT NULL,
  apartment varchar,
  postal_code varchar,
  is_default boolean NOT NULL
);
CREATE INDEX user_addresses_user_id_idx ON user_addresses(user_id);
CREATE TABLE refresh_tokens(
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users(id),
  token_hash varchar NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  revoked boolean NOT NULL,
  created_at timestamptz NOT NULL
);
CREATE INDEX refresh_tokens_user_id_idx ON refresh_tokens(user_id);
CREATE INDEX refresh_tokens_expires_at_idx ON refresh_tokens(expires_at);
CREATE INDEX refresh_tokens_created_at_idx ON refresh_tokens(created_at);
CREATE TABLE outbox_events(id uuid PRIMARY KEY, aggregate_id uuid NOT NULL, event_type varchar NOT NULL, payload jsonb NOT NULL, published boolean NOT NULL, created_at timestamptz NOT NULL);
CREATE INDEX outbox_unpublished ON outbox_events(created_at) WHERE NOT published;
CREATE TABLE registration_jobs(user_id uuid PRIMARY KEY REFERENCES users(id), payload jsonb NOT NULL, done boolean NOT NULL DEFAULT false);