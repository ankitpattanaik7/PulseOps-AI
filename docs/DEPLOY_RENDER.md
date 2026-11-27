# Free public deployment (Vercel + Render + Neon)

This guide publishes the React UI on Vercel Hobby, the API on Render Free, and persistent PostgreSQL on Neon Free. It is a no-cost portfolio demo within the providers' current limits, not a production uptime guarantee. No payment method or paid resource is needed for the essential demo, but providers may revise plans and quotas.

## Free-tier tradeoffs

- Render Free sleeps after 15 minutes without inbound traffic and typically needs about a minute to start again. Its filesystem is ephemeral, so the database is external and trained model artifacts are built into the container image.
- Neon Free has usage and storage limits. Use its pooled PostgreSQL URL for `DATABASE_URL`; do not use Render's free Postgres because that database expires after 30 days.
- Vercel Hobby is intended for personal, non-commercial use. The demo is presented as a personal portfolio project.
- The free Render API has a 512 MB RAM ceiling. The app builds models into the image and uses one worker, but a free instance may still restart if its memory use exceeds the quota. This deployment must be smoke-checked after each deploy.

## 1. Create the database

1. Create a Neon Free project and database.
2. Copy the pooled connection string (`postgresql://...`). Keep it private. The API normalizes this scheme to the installed psycopg driver.

## 2. Deploy the API on Render

1. Sign in to Render and select **New > Blueprint** for the GitHub repository and `main` branch.
2. Review `render.yaml` before applying. It declares one `plan: free` web service, no Render database, no paid add-ons.
3. Enter the Neon pooled URI for `DATABASE_URL` and the exact Vercel origin for `CORS_ORIGINS` (for example `https://pulseops-ai.vercel.app`). Generate `JWT_SECRET` and `METRICS_TOKEN` when prompted; do not reuse or publish them.
4. Wait for image build, model training, database migrations, then visit the Render URL ending in `/health`.

If the final Vercel domain isn't known yet, use the initial Vercel project domain later and then update `CORS_ORIGINS` on Render and redeploy.

## 3. Deploy the UI on Vercel

1. Import the same GitHub repository into Vercel.
2. Set **Root Directory** to `frontend`. Framework preset: Vite. Build command: `npm run build`; output directory: `dist`.
3. Add `VITE_API_BASE_URL` with the Render API base URL, e.g. `https://pulseops-ai-api.onrender.com` (no trailing slash). This is a public endpoint, not a secret.
4. Deploy. `frontend/vercel.json` rewrites client-side routes to `index.html` so refresh works on nested pages.
5. If Vercel chose another domain, update Render `CORS_ORIGINS` to that exact origin and redeploy Render.

## 4. Verify and secure the demo

1. Open the Vercel site and wait for the first API wake-up if Render has been idle.
2. Register the first account using `BOOTSTRAP_ADMIN_EMAIL` to receive bootstrap admin privileges.
3. Verify login, dashboard, incidents, and `/health`. Trigger only simulator faults. Remediation remains simulated and approval-gated.
4. After the initial admin is created, set `REGISTRATION_ENABLED=false` in Render and redeploy to prevent public signups.
5. Keep all credentials in the provider's server-side environment settings. Never place secrets in Vercel `VITE_*` variables or commit `.env` files.

The assistant fallback works without an LLM key. Synthetic metrics are labeled as simulation. Optional Prometheus/Grafana are not deployed in the free hosted profile; run them locally using the documented Compose monitoring profile.

Official plan references: [Render free instance limits](https://render.com/docs/free), [Neon free plan and quotas](https://neon.com/pricing), [Vercel Hobby plan](https://vercel.com/docs/plans/hobby), and [Vercel Vite deployments](https://vercel.com/docs/frameworks/frontend/vite).
