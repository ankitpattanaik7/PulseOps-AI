# Free public demo deployment

PulseOps AI can be published for a $0 demo using Vercel (frontend), Render Free (FastAPI), and Neon Free (PostgreSQL). Free plans have quotas and can change; this is suitable for a portfolio demo, not a production availability commitment.

## Free-tier behavior

- Render Free services sleep after a period without traffic and can take about a minute to wake. Their local filesystem is ephemeral, so model artifacts and local database files must not be treated as durable.
- Neon Free PostgreSQL provides persistent database storage subject to its current quotas. Use its pooled connection string for the API's `DATABASE_URL`.
- Vercel Hobby is free for personal projects. The Vercel deployment needs the repository's `frontend` directory as its project root.
- Expect $0 only while all providers' free quotas and terms are respected. Do not attach paid plans or add billing resources for this demo.

## Deployment sequence

1. Create a Neon free project and copy its pooled PostgreSQL connection URI. Do not commit the URI.
2. In Render, create a Blueprint from this repository using `render.yaml`. Set `DATABASE_URL` to the Neon URI and `CORS_ORIGINS` to the exact eventual Vercel origin. Keep the generated JWT secret private.
3. In Vercel, import this Git repository and set the project root to `frontend`. Set `VITE_API_BASE_URL` to the deployed Render API origin (for example, `https://pulseops-ai-api.onrender.com`, without a trailing slash), then deploy.
4. Set Render's `CORS_ORIGINS` to the exact Vercel origin shown by Vercel (for example, `https://pulseops-ai.vercel.app`) and redeploy the API.
5. Open the Vercel URL, register the first account, and verify the dashboard and API health endpoint. Turn off public registration in Render after creating the demo account if the application supports that setting.

The frontend uses the Render API origin for REST and WebSocket traffic. The Vercel rewrite supports client-side routes on refresh.

## Before sharing

- Confirm the Render health check at `/health` reports healthy.
- Visit the Vercel domain after the Render service has started; the first API call can be slow after sleep.
- Do not enable real-infrastructure remediation for a public demo. The included simulator is the safe demonstration target.
- Keep API secrets in provider environment settings, never in `VITE_*` variables or Git.

## Local development remains free

Use the existing Docker Compose instructions in the README for the complete local stack. The hosted free demo is a lightweight presentation deployment and does not include optional Prometheus/Grafana services.
