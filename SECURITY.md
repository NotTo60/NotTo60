# Security policy

## Reporting a vulnerability

Report security issues privately. Do not open a public GitHub issue for them.

- Email [ybp987@gmail.com](mailto:ybp987@gmail.com).
- Or use the repository **Report a vulnerability** form, if private vulnerability reporting is enabled under Settings → Code security.

Include what you found, how to reproduce it, and the impact you expect. You should get an acknowledgement within a few days.

## Scope

This repository publishes a daily trivia README. The file `src/data/trivia_database.db.gz` is encrypted so the answers are not sitting in git in plaintext. It is not a store of personal data.

In scope:

- Disclosure or misuse of GitHub Actions secrets (`OPENAI_API_KEY`, `TRIVIA_DB_PASSWORD`, `TRIVIA_DB_SALT`, or the workflow `GITHUB_TOKEN`)
- A workflow change that can push to the repository, or comment on and close issues, beyond the daily update
- Compromise of the job that commits the README and the encrypted database

Out of scope:

- The published trivia, facts, and leaderboard, which are meant to be public
- Rate limits or quota errors from the OpenAI or GitHub APIs

## Supported versions

Security fixes land on the default branch, `main`.
