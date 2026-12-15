CREATE TABLE runs (
  id bigserial PRIMARY KEY,
  source text NOT NULL,
  target text NOT NULL,                 -- board token, company, thread id
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'ok', 'failed')),
  seen int NOT NULL DEFAULT 0, inserted int NOT NULL DEFAULT 0, updated int NOT NULL DEFAULT 0,
  unchanged int NOT NULL DEFAULT 0, closed int NOT NULL DEFAULT 0, skipped int NOT NULL DEFAULT 0,
  error text
);

-- The sanitised raw posting. Derived fields live in other tables and carry the version of the processor that made them.
CREATE TABLE raw_postings (
  source text NOT NULL,
  external_id text NOT NULL,
  title text NOT NULL,
  company text NOT NULL,
  location text NOT NULL DEFAULT '',
  text text NOT NULL,
  url text NOT NULL,
  published text,
  extra jsonb NOT NULL DEFAULT '{}',
  content_hash text NOT NULL,
  first_seen timestamptz NOT NULL DEFAULT now(),
  last_changed timestamptz NOT NULL DEFAULT now(),
  last_seen_run bigint REFERENCES runs(id),
  closed_at timestamptz,
  PRIMARY KEY (source, external_id)
);

CREATE TABLE schema_events (
  id bigserial PRIMARY KEY,
  run_id bigint REFERENCES runs(id),
  source text NOT NULL, kind text NOT NULL, field text NOT NULL, example text NOT NULL,
  seen_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE jobs (
  id bigserial PRIMARY KEY,
  source text NOT NULL,
  target text NOT NULL,
  params jsonb NOT NULL DEFAULT '{}',
  every interval NOT NULL,
  next_run timestamptz NOT NULL DEFAULT now(),
  attempts int NOT NULL DEFAULT 0,
  state text NOT NULL DEFAULT 'idle' CHECK (state IN ('idle', 'running', 'failed')),
  last_error text,
  UNIQUE (source, target)
);
