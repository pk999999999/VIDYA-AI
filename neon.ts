import { defineConfig } from "@neon/config/v1";

// Seeded by `neon config init --from-branch` from production.
// The AI Gateway is not readable from a branch (always available, credential-gated), so add
// `aiGateway: true` if the policy should declare it.
export default defineConfig({
  preview: {
    realtime: { allowedOrigins: ["http://127.0.0.1:8000", "http://localhost:8000"] },
  },
  auth: true,
  aiGateway: true,
  functions: {
    signalcut: {
      name: "SignalCut evidence assistant",
      source: "functions/signalcut.ts",
      env: {
        SIGNALCUT_REALTIME_SECRET: { value: process.env.NEON_REALTIME_SECRET, required: true },
      },
    },
  },
  buckets: {
    uploads: { access: "private" },
  },
});
