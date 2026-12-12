# SignalCut Eve agent

Optional conversational interface to the local SignalCut evidence API. See the root README for the verified dashboard and Neon integration.

Use Node.js 26 as declared in package.json. Run npm ci, configure a supported model provider for the model in agent/agent.ts, then npm run dev. A live model conversation has not been verified; the dashboard does not require this agent.

Start the app first. Offline mode: set SIGNALCUT_API_URL=http://127.0.0.1:8001. Neon mode: use http://127.0.0.1:8000 and supply a current signed-in user's JWT through SIGNALCUT_AGENT_BEARER_TOKEN. Treat the token as a secret and refresh it when it expires. The helper only permits loopback HTTP URLs and never follows redirects.

Tools expose shareable transcript evidence, backlog triage, and watch plans. Private recordings are excluded. Instructions require exact source timestamps, distinguish transcript claims from verification, and explain missing evidence. No messages are automatically sent to teammates.

Validation: npm run typecheck and npm run build.
