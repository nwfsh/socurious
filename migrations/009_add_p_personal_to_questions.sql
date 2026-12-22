-- personal classifier (ADR 014): store how sure it is the question is about the person answering, 0-1
-- the api only serves p_personal >= 0.7 (on top of p_general >= 0.8). nothing is deleted, the rest can become a discussion deck
-- NULL = not classified yet. the api doesnt serve those either, so run the backfill right after this migration
ALTER TABLE questions ADD COLUMN p_personal NUMERIC(4,3) CHECK (p_personal >= 0 AND p_personal <= 1);
CREATE INDEX idx_questions_p_personal ON questions(p_personal);
