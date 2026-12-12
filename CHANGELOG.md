# Hackathon completion changes

## App functionality
- Added Postgres persistence while retaining an explicit offline SQLite mode and one-time migration of legacy local data.
- Added per-account recording/focus isolation and JWT verification, account screens, and sign-out handling.
- Added private media upload, signed playback, timestamp seeking, and deletion cleanup.
- Added caption replacement while preserving recording identity and media.
- Added a deployed Neon Function for authenticated Realtime queries, model discovery, and bounded evidence-based AI requests; AI is unavailable pending credits, by user choice.
- Added live recording synchronization and sealed-query renewal, with local-origin restrictions.
- Fixed Auth SDK token-shape compatibility and an API middleware error exposed by live tests.
- Preserved deterministic ranking, exact quotes, private-recording restrictions, editable drafts, and budgeted non-overlapping watch plans.

## Neon and configuration
- Installed the Neon CLI and linked the specified existing project/organization.
- Installed `neon-postgres@plugins-cli` 3.1.1, including seven skills and the OAuth MCP endpoint; preserved existing Codex settings and existing MCP entries without adding a duplicate direct Neon server.
- Created and used isolated `signalcut-dev`; deployed the `signalcut` Function and configured localhost Realtime origins. Existing Auth and private uploads services were retained.
- Added project dependencies, TypeScript configuration, browser SDK bundle, and local environment configuration. Credentials remain excluded from the archive.

## Verification and handoff
- Expanded Python coverage to 17 passing tests, including randomized planning, owner isolation, JWT and transcript edge cases, and legacy migration.
- Added offline and live Chrome browser checks, two-account access tests, media playback, Realtime renewal/edit tests, and desktop/mobile screenshots.
- Added offline launcher and updated setup/build scripts and optional Eve API authentication.
- Updated README with actual setup steps, demo walkthrough, verification commands, and explicit unverified/disabled features.
- Packaged source and browser assets without local secrets, databases, installed dependencies, or temporary test files.
