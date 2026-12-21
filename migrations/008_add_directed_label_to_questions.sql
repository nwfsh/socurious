-- directed classifier (ADR 012/013): store its call on every question instead of deleting anything
-- directed_label = general / fixable / unsalvageable (the model's most likely label)
-- p_general      = how sure it is the question is general, 0-1. the api only serves p_general >= 0.8
-- NULL = not classified yet. the api doesnt serve those either, so run the backfill after this migration
ALTER TABLE questions ADD COLUMN directed_label TEXT CHECK (directed_label IN ('general', 'fixable', 'unsalvageable'));
ALTER TABLE questions ADD COLUMN p_general NUMERIC(4,3) CHECK (p_general >= 0 AND p_general <= 1);
CREATE INDEX idx_questions_p_general ON questions(p_general);
