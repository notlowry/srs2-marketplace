-- Сгенерировано scripts/generate_schema.py; исходные колонки сохранены.
CREATE TYPE product_status AS ENUM ('draft','active','archived','blocked');
CREATE TYPE review_status AS ENUM ('visible','hidden');
CREATE TABLE categories(
  id int PRIMARY KEY,
  name varchar NOT NULL,
  parent_id int REFERENCES categories(id),
  commission_rate decimal(5,2) NOT NULL,
  CHECK(commission_rate BETWEEN 0 AND 100)
);
CREATE INDEX categories_parent_id_idx ON categories(parent_id);
CREATE TABLE products(
  id uuid PRIMARY KEY,
  merchant_id uuid NOT NULL,
  category_id int NOT NULL REFERENCES categories(id),
  title varchar NOT NULL,
  description text,
  price decimal(12,2) NOT NULL,
  status product_status NOT NULL,
  rating_avg decimal(3,2) NOT NULL,
  reviews_count int NOT NULL,
  created_at timestamptz NOT NULL,
  updated_at timestamptz,
  CHECK(price > 0),
  CHECK(rating_avg BETWEEN 0 AND 5 AND reviews_count >= 0)
);
CREATE INDEX products_merchant_id_idx ON products(merchant_id);
CREATE INDEX products_category_id_idx ON products(category_id);
CREATE INDEX products_status_idx ON products(status);
CREATE INDEX products_created_at_idx ON products(created_at);
CREATE TABLE product_images(
  id uuid PRIMARY KEY,
  product_id uuid NOT NULL REFERENCES products(id),
  url varchar NOT NULL,
  sort_order int NOT NULL
);
CREATE INDEX product_images_product_id_idx ON product_images(product_id);
CREATE TABLE product_attributes(
  id uuid PRIMARY KEY,
  product_id uuid NOT NULL REFERENCES products(id),
  name varchar NOT NULL,
  value varchar NOT NULL
);
CREATE INDEX product_attributes_product_id_idx ON product_attributes(product_id);
CREATE TABLE reviews(
  id uuid PRIMARY KEY,
  product_id uuid NOT NULL REFERENCES products(id),
  user_id uuid NOT NULL,
  order_item_id uuid NOT NULL UNIQUE,
  rating int NOT NULL,
  comment text,
  status review_status NOT NULL,
  created_at timestamptz NOT NULL,
  CONSTRAINT chk_rating CHECK(rating BETWEEN 1 AND 5)
);
CREATE INDEX reviews_product_id_idx ON reviews(product_id);
CREATE INDEX reviews_user_id_idx ON reviews(user_id);
CREATE INDEX reviews_order_item_id_idx ON reviews(order_item_id);
CREATE INDEX reviews_status_idx ON reviews(status);
CREATE INDEX reviews_created_at_idx ON reviews(created_at);
CREATE TABLE outbox_events(id uuid PRIMARY KEY, aggregate_id uuid NOT NULL, event_type varchar NOT NULL, payload jsonb NOT NULL, published boolean NOT NULL, created_at timestamptz NOT NULL);
CREATE TABLE processed_events(event_id uuid PRIMARY KEY, processed_at timestamptz NOT NULL);
CREATE INDEX outbox_unpublished ON outbox_events(created_at) WHERE NOT published;
