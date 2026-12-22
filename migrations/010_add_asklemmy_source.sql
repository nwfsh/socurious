-- ADR 015: reddit shut down every .rss feed on 2026-11-13, so new questions come from lemmy's public api instead
-- the reddit sources stay (their questions are already in the table), the loader just skips platforms without a working adapter
INSERT INTO sources(name, platform, url) VALUES
    ('c/asklemmy', 'lemmy', 'https://lemmy.world/c/asklemmy')
ON CONFLICT (name) DO NOTHING;
