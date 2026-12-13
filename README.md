# SignalCut — find the minutes that matter

Hackathon implementation of **Problem 47: The 90-Minute Video**. Turn a video backlog into focus-specific Watch / Skim / Skip recommendations, exact transcript evidence, and a watch plan that fits your available time.

## Run locally

Requirements: Python 3.11+ and Node.js/npm (tested with Python 3.13). Run `setup.cmd` once to install dependencies and build the browser bundle.

- **Neon mode:** run `run-local.cmd`, open http://127.0.0.1:8000, and create an account or sign in. Existing `.env.local` contains this machine's Neon configuration. Keep it private.
- **Offline demo:** run `run-offline.cmd`, open http://127.0.0.1:8001, then select **Load fictional demo**. This mode uses local SQLite, requires no cloud account, and disables cloud services. It is a single-user workspace.

Leave the server terminal open. The app binds to loopback. Stop it with Ctrl+C. The ZIP excludes credentials, recordings, installed dependencies, and local Neon linkage; run setup on a new machine and either use offline mode or link your own Neon project.

## Demo walkthrough

1. Load the seven clearly labeled fictional recordings.
2. Set your focus to onboarding and activation. Compare Watch / Skim / Skip and review the reasons.
3. Open a recording to inspect exact timestamps, quotes, unsupported claims, visual-context warnings, prerequisites, repetition, or uncertain captions.
4. Search the backlog for disagreement or a topic; generate a five-minute watch plan.
5. Add a public YouTube URL to fetch available captions and their real timestamps automatically. SRT, VTT, timestamped TXT, and pasted captions remain available. Existing recordings support replacing captions without losing their identity or attached media.
6. In Neon mode, attach an MP4, WebM, MP3, WAV, or M4A file up to 100 MB. Playback uses private, short-lived signed URLs; timestamp buttons seek within the recording.
7. Prepare an editable team note from a shareable recording. Private recordings cannot be exported as team notes or included in agent/AI evidence. Nothing is automatically sent.
8. Open a second signed-in tab to see recording changes synchronize live.

## Architecture and services

FastAPI/Python provides transcript parsing, deterministic evidence ranking, time-budget planning, validation, and owner-scoped APIs. SQLAlchemy uses SQLite offline or psycopg/Postgres online. Plain JavaScript/CSS provides the responsive UI; esbuild bundles Neon Auth and Realtime clients.

Neon integration includes JWT-verified accounts, Postgres persistence, private S3-compatible object storage, a deployed TypeScript Function, and sealed, owner-filtered Realtime queries with renewal. Sign-up, sign-in, sign-out, and password-reset screens are implemented. Password-reset email delivery has not been verified with a real mailbox.

This workspace is linked to project `hidden-bar-48012220`, organization `org-aged-tooth-98544394`, isolated development branch `signalcut-dev` (`br-silent-recipe-bij8otmp`). Production data was not migrated or used for tests. `neon.ts` declares the services. Use the Neon CLI to manage deployment and environment values; never commit `.env.local`.

The Neon Codex plugin provides its seven agent skills and OAuth MCP server. Existing Codex configuration was preserved. Restart Codex to load newly installed plugin tools if they are not visible in the current session.

## AI and evidence boundaries

**AI answers are deliberately unavailable for now**, as requested: Neon AI Gateway has no enabled models/credits. Search, recommendations, timestamp evidence, watch plans, captions, accounts, storage, and live synchronization work without model calls. The UI explains the unavailable state and does not invent an answer.

Ranking and warning detection are transparent heuristics, not semantic understanding or independent fact checking. YouTube import uses captions made available by YouTube; videos without accessible captions or blocked by YouTube cannot be analyzed from the URL alone. The app does not analyze slides or automatically transcribe uploaded media. `scripts/transcribe.py` is an optional faster-whisper helper requiring a separate installation/model download; real speech transcription was not part of the verified checks.

`eve-agent/` contains an optional Eve agent with evidence-oriented tools. Its live model conversation requires a separately configured model provider and was not verified. For cloud API access it needs a current `SIGNALCUT_AGENT_BEARER_TOKEN`; for offline use set `SIGNALCUT_API_URL=http://127.0.0.1:8001`.

## Verification

```powershell
python -m unittest discover -s tests -v
npm run typecheck
npm run build
# Start run-offline.cmd before this browser check:
npm run test:browser
# Start run-local.cmd with configured Neon services before this live check:
npm run test:neon
```

Browser checks require installed Google Chrome. The live check creates disposable test accounts/data in the configured branch and writes temporary credentials under ignored `tmp/`; use only a development branch. `scripts/neon-followup-check.cjs` uses those temporary test credentials to check live-query renewal and edits.

Verified: 17 Python tests including owner isolation, JWT validation, legacy SQLite migration, transcript edge cases, private exports, origin checks, and 100 randomized watch-plan budget/non-overlap cases. Offline browser flows and live Neon flows passed, including two-account isolation, reload persistence, private media upload/playback/deletion, cross-tab creation and caption edits after subscription renewal, authentication, Function authorization, no-credit AI state, and mobile layout. This is evidence for tested scenarios, not a guarantee against all possible bugs.

Build the credential-free submission archive with `python scripts/package.py`. See `CHANGELOG.md` for the integration and verification changes.
