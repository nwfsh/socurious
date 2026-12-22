# Notes for AI agents working on socurious

## Commits

- Commit straight to `main`. No new branches.
- Make small commits, one per change or feature, not one big commit.
- **Show me the commit messages first** and wait for my OK before committing.
- **Ask before pushing.** Pushing to `main` deploys the site (Vercel) and the API (Render).

### How to write commit messages

Write them the way I do: casual, plain words, past tense, and specific about what changed. Put details after `->` or in brackets, and join things with `+` or `n`. One line per change.

Good:

```
feat: added brand new intimacy levels (Surface Level, Diving Deeper or Abyss) you can pick from n removing intimacy slider
feat: added end session -> shows how many question you went through + animation, added feature to show whos turn it is
feat: keep questions aimed at one group (like "Ladies, ...") instead of deleting them -> still hidden from the deck, saved for girls/guys night decks later
```

Not like this:

- Too vague: `feat: level boxes`, `feat: end session summary`. I can't tell what changed.
- Too long or formal: paragraphs of full sentences explaining everything.
- Jargon or terse bullet fragments that are hard to understand later.

If one commit covers several things (e.g. they're all in the same file), use the first change as the title and add the others as more lines like the above in the body.

Use `feat:` for new things and changes, `fix:` for bug fixes, `docs:` for ADRs, guidelines and notes. No scope in brackets (not `feat(directed):`).

## Other ways I like to work

- **Comment things out instead of deleting them** when I say to remove a feature, so it's easy to bring back. Leave a short note saying how to bring it back.
- **Machine learning:** fit anything that learns from data (vocabulary, IDF, scalers) on train only, and refit it inside each cross-validation fold. Never on test.
- **Results go in `notebooks/result.ipynb` too**, and re-run it after adding them.
- **Labelling:** one label per pass. Don't make me switch between two decisions on each question.
- **Clean feed first:** I'd rather lose some good questions than show bad ones.
