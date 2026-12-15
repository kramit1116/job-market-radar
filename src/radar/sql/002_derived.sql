-- Derived fields. Each row records the versions of the processors that made it; a changed version means "rebuild this row".
CREATE TABLE derived (
  source text NOT NULL,
  external_id text NOT NULL,
  skills text[] NOT NULL DEFAULT '{}',
  seniority text NOT NULL,
  seniority_basis text NOT NULL,
  work_mode text NOT NULL,
  country text NOT NULL DEFAULT '',
  versions jsonb NOT NULL,
  computed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source, external_id),
  FOREIGN KEY (source, external_id) REFERENCES raw_postings (source, external_id) ON DELETE CASCADE
);

-- Duplicate clusters are recomputed as a whole (they depend on all postings), so they have their own version and table.
CREATE TABLE clusters (
  source text NOT NULL,
  external_id text NOT NULL,
  cluster_id text NOT NULL,           -- the representative's source:external_id
  is_representative boolean NOT NULL,
  version int NOT NULL,
  PRIMARY KEY (source, external_id),
  FOREIGN KEY (source, external_id) REFERENCES raw_postings (source, external_id) ON DELETE CASCADE
);
CREATE INDEX derived_skills ON derived USING gin (skills);
