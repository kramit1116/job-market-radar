-- A worker that dies after claiming a job must not stop its source for ever: the claim time lets another worker reclaim it.
ALTER TABLE jobs ADD COLUMN claimed_at timestamptz;
CREATE INDEX jobs_state_next ON jobs (state, next_run);
