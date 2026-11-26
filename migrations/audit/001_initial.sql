-- Сгенерировано scripts/generate_schema.py; исходные колонки сохранены.
CREATE TABLE audit_registry(id uuid PRIMARY KEY, created_at timestamptz NOT NULL, UNIQUE(id,created_at));
CREATE TABLE audit_logs(
  id uuid NOT NULL,
  trace_id uuid NOT NULL,
  service varchar NOT NULL,
  actor_id uuid,
  action varchar NOT NULL,
  entity varchar NOT NULL,
  entity_id uuid,
  payload jsonb,
  created_at timestamptz NOT NULL,
  PRIMARY KEY(id,created_at),
  FOREIGN KEY(id,created_at) REFERENCES audit_registry(id,created_at)
) PARTITION BY RANGE(created_at);

CREATE FUNCTION register_audit_logs() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
 INSERT INTO audit_registry(id,created_at) VALUES(NEW.id,NEW.created_at); RETURN NEW; END $$;
CREATE TRIGGER register_uuid BEFORE INSERT ON audit_logs FOR EACH ROW EXECUTE FUNCTION register_audit_logs();
CREATE FUNCTION verify_audit_registry() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM audit_logs WHERE id=NEW.id AND created_at=NEW.created_at) THEN RAISE EXCEPTION 'registry without row'; END IF; RETURN NEW; END $$;
CREATE CONSTRAINT TRIGGER verify_registry AFTER INSERT ON audit_registry DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION verify_audit_registry();

CREATE INDEX audit_logs_trace_id_idx ON audit_logs(trace_id);
CREATE INDEX audit_logs_actor_id_idx ON audit_logs(actor_id);
CREATE INDEX audit_logs_entity_id_idx ON audit_logs(entity_id);
CREATE INDEX audit_logs_created_at_idx ON audit_logs(created_at);
