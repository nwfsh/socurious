-- our own intimacy levels (ADR 016): 0 Surface Level, 1 Diving Deeper, 2 Abyss, from the depth model (src/ml/depth/model.py)
-- replaces the cut-offs on the pretrained intimacy_score for the site's levels (intimacy_score stays, nothing deleted)
-- NULL = not scored yet. run the backfill right after this migration, BEFORE pushing the api change
ALTER TABLE questions ADD COLUMN depth SMALLINT CHECK (depth IN (0, 1, 2));
CREATE INDEX idx_questions_depth ON questions(depth);
