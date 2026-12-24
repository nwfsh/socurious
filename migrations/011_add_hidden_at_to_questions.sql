-- hand-picked blacklist: questions i hide from the site while playing (the admin hide button, POST /questions/{id}/hide)
-- nothing is deleted. NULL = shown, a time = hidden since then. unhide by setting it back to NULL (DELETE /questions/{id}/hide)
-- run this BEFORE pushing the api change, the api filters on this column
ALTER TABLE questions ADD COLUMN hidden_at TIMESTAMPTZ;
