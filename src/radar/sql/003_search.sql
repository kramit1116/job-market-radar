-- Full-text index: title weighs more than the body. The expression index keeps the column list of raw_postings unchanged.
CREATE INDEX raw_postings_fts ON raw_postings USING gin (
  (setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', company), 'B') || setweight(to_tsvector('english', text), 'C'))
);

-- Embeddings are stored as float4 arrays so that tests need no extension. When pgvector is present (docker compose, CI) the
-- vector backend in radar.search uses it; the stored vectors are the same either way.
CREATE TABLE embeddings (
  source text NOT NULL,
  external_id text NOT NULL,
  model text NOT NULL,
  vec real[] NOT NULL,
  PRIMARY KEY (source, external_id, model),
  FOREIGN KEY (source, external_id) REFERENCES raw_postings (source, external_id) ON DELETE CASCADE
);
