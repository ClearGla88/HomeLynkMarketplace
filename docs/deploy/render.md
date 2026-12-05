# Deploy HomeLynk on Render

HomeLynk runs on Render as **one Docker web service** that answers the API under `/api` and serves the built React app for every other page, plus **one PostgreSQL database**. `render.yaml` in the repository root describes both, so Render can create them in one step (a "Blueprint").

Why one service: the session cookie is `SameSite=Lax`, and `onrender.com` is on the Public Suffix List, so two `onrender.com` services count as two different sites and the browser wouldn't send the cookie from one to the other. On one origin it always works.

Facts about Render below link to their source. Anything marked **UNVERIFIED** couldn't be confirmed from Render's documentation while this guide was written (December 2026); check it before relying on it.

## What you get and what it costs

| Part | Name in render.yaml | Plan | Monthly cost |
|---|---|---|---|
| Web service (Docker), always on | `homelynk` | `starter` (0.5 CPU, 512 MB; new plan ID `0.5c-512mb`) | $7 ([Render](https://render.com/hosting/docker)) |
| PostgreSQL 16 | `homelynk-db` | `basic-256mb` (256 MB RAM; new plan ID `0.1c-256mb`) | about $6 ([Render](https://render.com/articles/how-much-does-cloud-application-hosting-cost-for-small-businesses)) |
| Database storage | `diskSizeGB: 1` | $0.30 per GB a month ([Render pricing](https://render.com/pricing)) | $0.30 |
| **Total** | | | **about $13.30**, plus your workspace plan's fee, if any |

- Render renamed its plans in August 2026 (`starter` is now `0.5c-512mb`, `basic-256mb` is now `0.1c-256mb`); the old names "remain valid across all Render tooling, including API requests and Blueprint files" ([Compute plans](https://render.com/docs/compute-plans)).
- Compute is billed on top of the workspace plan: Hobby is $0, Pro $25 and Scale $499 a month ([Render](https://render.com/articles/render-hobby-vs-pro-vs-scale)).
- 1 GB holds the accounts, projects and bids for a long time; photos and documents go to S3, not the database. Storage can grow later without downtime but never shrink; sizes are 1 GB or a multiple of 5 GB. Leaving `diskSizeGB` out would give this plan 15 GB ($4.50) ([Blueprint spec](https://render.com/docs/blueprint-spec)).

**Why not the free plans:** free web services spin down after 15 idle minutes, and a free Postgres database expires after 30 days, with a 14-day grace period to upgrade ([Render](https://render.com/articles/platforms-with-a-real-free-tier-for-developers-in-2026)). Free web services also can't send email over SMTP (ports 465 and 587 are blocked; port 25 is blocked on every plan) ([Render](https://render.com/articles/can-i-send-email-over-smtp-from-render)), and have no Shell, one-off jobs or persistent disks ([Deploy for free](https://render.com/docs/free)).

## Region and data residency

Render has five regions: Oregon, Ohio, Virginia, Frankfurt and Singapore; none is in Canada ([Regions](https://render.com/docs/regions)). `render.yaml` uses **Ohio** (US East), the closest to Ontario, for both the service and the database. They must share a region to talk over Render's private network, and a region can't be changed after creation ([Blueprint spec](https://render.com/docs/blueprint-spec)).

So HomeLynk's database, logs and any locally stored uploads live in the United States. PIPEDA doesn't prohibit sending personal information to another country for processing, but HomeLynk stays accountable for it, should protect it by contract, and must be open about it: tell people, ideally when you collect their information, that it may be processed outside Canada and may be accessible to that country's courts, law enforcement and national security authorities ([OPC guidelines for processing personal data across borders](https://www.priv.gc.ca/en/privacy-topics/airports-and-borders/gl_dab_090127/)). Say this in the privacy policy. To keep uploaded photos in Canada, use an S3 bucket in `ca-central-1` (Montreal). Get legal advice on the details.

## Deploy, step by step

You need: the code merged to `main` on GitHub, an authorized Render workspace with billing, the email address of the first admin, Aric's receiving address, SMTP credentials and a decided homeowner lead fee.

1. In the [Render Dashboard](https://dashboard.render.com), open **My Workspace**, then **New > Blueprint**.
2. Connect the GitHub repository and choose the `main` branch. Render reads `render.yaml` and lists what it will create: the web service `homelynk` and the database `homelynk-db`.
3. Render asks for every variable marked `sync: false`. Fill in now:
   - `HOMELYNK_BOOTSTRAP_ADMIN_EMAIL`: the first admin's email (see [First admin](#first-admin)).
   - `HOMELYNK_BOOTSTRAP_ADMIN_NAME`: their name.
   - `HOMELYNK_EMAIL_FROM`: for example `HomeLynk <no-reply@yourdomain.ca>` (blank keeps the placeholder sender).
   - `HOMELYNK_TEAM_EMAIL`: Aric's address until the HomeLynk domain inbox is ready.
   - `HOMELYNK_MAILING_ADDRESS`: the business mailing address used for email consent.
   - `HOMELYNK_SMTP_HOST`, `HOMELYNK_SMTP_USER`, `HOMELYNK_SMTP_PASSWORD`: your mail provider's details.
   - `HOMELYNK_HOMEOWNER_LEAD_FEE`: the agreed whole-dollar amount; use `0` only for an explicitly free promotion.

   The Blueprint defaults to SMTP, so configure it before creating the first admin. Until SMTP and the team address are configured, public forms show an error instead of claiming to send. Until the lead fee is set, new contractor interest is disabled. Render only asks for `sync: false` variables once; later changes are made in the Environment tab ([Blueprint spec](https://render.com/docs/blueprint-spec)).
4. Click **Apply**. Render creates the database, generates `HOMELYNK_SECRET_KEY`, builds the Docker image (frontend build, then Python dependencies; a few minutes) and starts the service. On startup HomeLynk applies the database migrations and creates the first admin.
5. Open the service in the Dashboard. Its address is at the top, `https://homelynk.onrender.com` or similar (Render may add a suffix if the name is taken; **UNVERIFIED**). Open `<address>/api/health`. You should see:

   ```json
   {"status": "ok", "database": "ok", "commit": "1a2b3c4"}
   ```

   `commit` is the deployed Git commit. A `503` with `"database": "unreachable"` means the service can't reach Postgres; check the database's status page.
6. Sign in as the first admin (below), then work through [Before launch](#before-launch).

From then on, every commit to `main` deploys automatically (`autoDeployTrigger: commit`, which replaced the older `autoDeploy: true` ([Blueprint spec](https://render.com/docs/blueprint-spec))). Render keeps the old version serving until the new one passes the health check at `/api/health` ([Deploys](https://render.com/docs/deploys)).

## Environment variables

`render.yaml` sets the first column's values on the first deploy. Change any of them later in the service's **Environment** tab; saving redeploys the service. The full list, with defaults, is in [`.env.example`](../../.env.example) and the README's Configuration section.

| Variable | First deploy | Notes |
|---|---|---|
| `HOMELYNK_SECRET_KEY` | generated by Render | Random 256-bit value ([Blueprint spec](https://render.com/docs/blueprint-spec)). Signs sessions and email links; changing it signs everyone out. HomeLynk refuses to start on Postgres without one. To make your own: `python manage.py generate-secret`. |
| `HOMELYNK_DATABASE_URL` | from `homelynk-db` | The database's internal connection string (private network). |
| `HOMELYNK_AUTO_MIGRATE` | `1` | Migrations run at startup. Fine with one instance. |
| `HOMELYNK_SEED` | `0` | Never create the demo accounts (their password is published) on this database. |
| `FORWARDED_ALLOW_IPS` | `*` | Lets uvicorn take the visitor's IP from Render's proxy headers. Read [Client IPs and rate limits](#client-ips-and-rate-limits). |
| `HOMELYNK_PUBLIC_URL` | not set | Falls back to `RENDER_EXTERNAL_URL`, which Render sets to the service's full `onrender.com` URL ([Default environment variables](https://render.com/docs/environment-variables)). If you set it, it must be exactly that address, `https://<name>.onrender.com`, with no trailing slash (or your custom domain, later). Email links, Stripe return pages and the Stripe webhook (`HOMELYNK_PUBLIC_URL` + `/api/billing/stripe/webhook`) are built from it. |
| `HOMELYNK_EMAIL_BACKEND` | `smtp` | Configure the SMTP credentials before the first admin is created (see [Email](#email)). |
| `HOMELYNK_EMAIL_FROM`, `HOMELYNK_MAILING_ADDRESS`, `HOMELYNK_TEAM_EMAIL` | you | Sender, CASL mailing address, and Aric's receiving/reply-to address; the team address and SMTP are required for forms. |
| `HOMELYNK_SMTP_HOST`, `HOMELYNK_SMTP_USER`, `HOMELYNK_SMTP_PASSWORD` | you | Port 587 with STARTTLS is the default (`HOMELYNK_SMTP_PORT`, `HOMELYNK_SMTP_SECURITY`). |
| `HOMELYNK_SMS_BACKEND` | `console` | Switch to `twilio` with `HOMELYNK_TWILIO_ACCOUNT_SID`, `HOMELYNK_TWILIO_AUTH_TOKEN`, `HOMELYNK_TWILIO_FROM`. |
| `HOMELYNK_PAYMENTS_PROVIDER` | `demo` | Nobody is charged. Switch to `stripe` (see [Payments](#payments-stripe)). |
| `HOMELYNK_HOMEOWNER_LEAD_FEE` | unset | Set the agreed whole-dollar fee before accepting new interest; `0` explicitly means no charge. |
| `HOMELYNK_STRIPE_*` | you | Secret key, webhook secret, the two Pro Bidder price IDs, optional tax rate. |
| `HOMELYNK_STORAGE_BACKEND` | `local` | **Uploads are deleted on every deploy** until you switch to `s3` (see [Uploads](#uploads-switch-to-s3)). |
| `HOMELYNK_S3_BUCKET`, `HOMELYNK_S3_REGION`, `HOMELYNK_S3_PUBLIC_BASE_URL`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | you | Add `HOMELYNK_S3_ENDPOINT_URL` for a non-AWS store. |
| `HOMELYNK_BOOTSTRAP_ADMIN_EMAIL`, `HOMELYNK_BOOTSTRAP_ADMIN_NAME` | you | See [First admin](#first-admin). |
| `HOMELYNK_FRONTEND_DIST`, `HOMELYNK_UPLOAD_DIR` | set in the Docker image | `/app/frontend/dist` and `/app/data/uploads`. Don't override them. |
| `RENDER`, `RENDER_EXTERNAL_URL`, `RENDER_GIT_COMMIT` | set by Render | HomeLynk reads them for the default public URL, the `commit` in `/api/health` and a warning about local uploads ([Default environment variables](https://render.com/docs/environment-variables)). |

Render passes the service's environment variables to the Docker build as build arguments ([Docker on Render](https://render.com/docs/docker)). The Dockerfile reads one, `VITE_SHOW_DEMO`, which hides the demo-account buttons unless it's `true`; don't add it on Render. Keep secrets as ordinary environment variables: the Dockerfile copies only `frontend/` and `backend/`, so nothing else in the build context reaches the image.

## First admin

**Option 1: on first startup.** With `HOMELYNK_BOOTSTRAP_ADMIN_EMAIL` set, HomeLynk checks at every startup whether an active admin exists. If none does, it creates one (named by `HOMELYNK_BOOTSTRAP_ADMIN_NAME`) and emails a link to choose a password. The link works once and expires in 72 hours. It never promotes an account that already exists.

Configure SMTP before startup. If email is still `console`, no password link is made because it would land in the service log; the account is still created, so nobody else can sign up with that address. If delivery fails, fix the email settings and use Forgot password, or get the link with Option 2 below. Do not use the console email backend in production. Once you've signed in, you can delete the two variables.

**Option 2: from the Shell.** In the service's **Shell** tab (paid plans only; Starter qualifies ([SSH and Shell](https://render.com/docs/ssh))):

```bash
python manage.py invite-admin you@example.com "Your Name"
```

It creates the admin, or makes the account with that email an admin, and emails the set-password link. Add `--print-link` to also print the link in the Shell, for when email isn't working yet. While email is `console`, this is the only way to see the link: on Render the copy in the log has its token hidden (`HOMELYNK_CONSOLE_HIDE_LINKS`). Add more staff later from **Admin > Users & verification**.

## Before launch

Do these in order. Each one is a few environment variables; saving them redeploys the service.

### Email

1. Pick a provider (Postmark, SendGrid, Amazon SES, Mailgun...) and verify your sending domain there (SPF, DKIM, DMARC).
2. Set `HOMELYNK_EMAIL_BACKEND=smtp`, `HOMELYNK_SMTP_HOST`, `HOMELYNK_SMTP_USER`, `HOMELYNK_SMTP_PASSWORD`, `HOMELYNK_EMAIL_FROM`, `HOMELYNK_TEAM_EMAIL` (Aric's current address) and `HOMELYNK_MAILING_ADDRESS`. Use port 587 (STARTTLS, the default) or 465 (`HOMELYNK_SMTP_SECURITY=ssl`). Both work on paid instances; port 25 is blocked on every plan ([Render](https://render.com/articles/can-i-send-email-over-smtp-from-render)).
3. Submit each public form and confirm Aric receives it; verify that replying to a welcome email reaches the team. Ask counsel to review the consent copy and legal pages before launch.

### Payments (Stripe)

1. Set `HOMELYNK_STRIPE_SECRET_KEY` to your test key (`sk_test_...`) and wait for the redeploy.
2. In the Shell, run the setup. It shows which Stripe account the key belongs to and asks before creating the Pro Bidder product, its two CAD prices and the webhook endpoint:

   ```bash
   python manage.py stripe-setup --public-url https://homelynk.onrender.com
   ```

   `--public-url` must be the same address HomeLynk uses as its public URL: exactly `https://<name>.onrender.com` as shown on the service page (or `HOMELYNK_PUBLIC_URL` if you set it), with no trailing slash. Stripe's webhook goes to that address plus `/api/billing/stripe/webhook`, and the Stripe launch check compares the two. Add `--tax-rate` for a 13% Ontario HST tax rate, `--dry-run` to only look. It ends by printing the variables to set (price IDs and the webhook signing secret).
3. Set those, plus `HOMELYNK_PAYMENTS_PROVIDER=stripe`.
4. In Stripe, turn on the customer portal (it backs the "Stripe billing portal" link on the plan page).
5. Run a test top-up and a Pro Bidder subscription. For real payments, repeat with the live key and `--live`.
6. Set `HOMELYNK_HOMEOWNER_LEAD_FEE` to the agreed amount, then test interest, selection, payment and contact access.

### Uploads: switch to S3

A service's filesystem is wiped on every deploy and restart ([Deploys](https://render.com/docs/deploys)), so with `HOMELYNK_STORAGE_BACKEND=local` uploaded photos vanish at the next commit; HomeLynk logs a warning about this on Render. A persistent disk would keep them, but it's paid, can be attached to only one instance, and turns off zero-downtime deploys: the old instance stops before the new one starts ([Deploys](https://render.com/docs/deploys)). Use S3 instead:

1. Create a bucket (for example in `ca-central-1`), make the upload prefix publicly readable through a CDN or a bucket policy, and create an access key limited to that bucket.
2. Set `HOMELYNK_STORAGE_BACKEND=s3`, `HOMELYNK_S3_BUCKET`, `HOMELYNK_S3_REGION`, `HOMELYNK_S3_PUBLIC_BASE_URL`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`.

### Launch checks

Sign in as an admin and open **Admin > Launch checks**: it sends one real email and one real text, checks the Stripe setup and uploads a test file to S3. The same checks run from the Shell:

```bash
python manage.py check all --email-to you@example.com --sms-to 705-555-0123
python manage.py check email --to you@example.com
```

## Client IPs and rate limits

HomeLynk rate-limits sign-ins and forms per IP address. Behind Render's proxy every request arrives from the proxy, so uvicorn takes the visitor's address from the `X-Forwarded-For` header, and `FORWARDED_ALLOW_IPS="*"` tells it to trust that header from any peer. Without it, every visitor would share one address and one abuser could lock everyone out.

The catch: when every peer is trusted, uvicorn uses the **left-most** `X-Forwarded-For` entry, and Render's proxy appends to an `X-Forwarded-For` header the caller sent instead of replacing it ([Render community](https://community.render.com/t/accessing-client-ips-in-a-node-express-app/36282), [Render](https://render.com/articles/host-pocketbase-on-render)). So a caller could choose the address uvicorn reports.

The rate limiter doesn't rely on it. On Render (`RENDER=true`) it counts the `CF-Connecting-IP` header instead: every public request reaches Render through Cloudflare, which sets that header to the address it saw and overwrites any value the caller sent ([Render](https://render.com/articles/host-pocketbase-on-render)). See `client_ip` in `backend/ratelimit.py`. Requests without a valid header, such as calls over Render's private network, fall back to the connection address. The access log still shows uvicorn's address, so don't use it to identify a visitor.

To confirm on the live service, send 11 sign-in attempts within a minute, each with a different made-up email and a different fake `X-Forwarded-For` value. The per-IP limit is 10 a minute, so the 11th should answer `429` (different emails keep the per-account limit out of it).

## The database

- `ipAllowList: []` blocks every connection from outside Render; only services in the same workspace and region can connect, over the internal URL ([Blueprint spec](https://render.com/docs/blueprint-spec), [Create and connect](https://render.com/docs/postgresql-creating-connecting)). To connect from your own computer later, add your IP address in the database's **Access Control** settings. External connections always use TLS.
- Internal connections support TLS but don't require it ([Create and connect](https://render.com/docs/postgresql-creating-connecting)). HomeLynk's Postgres driver tries TLS first by default (libpq's `sslmode=prefer`) and stays on Render's private network either way. To insist on TLS, replace the generated `HOMELYNK_DATABASE_URL` with the internal URL plus `?sslmode=require`.
- PostgreSQL 16 matches the version the test suite passed on. Render also offers newer major versions; the version can't be changed after creation ([Blueprint spec](https://render.com/docs/blueprint-spec)).
- Backups: check what your plan includes on the database's **Recovery** page (**UNVERIFIED** here).

## Operating it

- **Shell, one-off jobs and pre-deploy commands** need a paid instance; Starter has all three ([Deploy for free](https://render.com/docs/free), [SSH and Shell](https://render.com/docs/ssh), [Blueprint spec](https://render.com/docs/blueprint-spec)). With more than one instance, set `HOMELYNK_AUTO_MIGRATE=0` and add `preDeployCommand: python manage.py migrate` to `render.yaml`.
- **Stay on one instance.** Rate limits are counted in the process's memory, so several instances would each enforce their own copy.
- **Changing `render.yaml`:** commit it to `main` and Render syncs the Blueprint. Variables marked `sync: false` are only asked for when the Blueprint is created; set or change them in the Dashboard ([Blueprint spec](https://render.com/docs/blueprint-spec)).
- **Startup refusals and warnings** appear at the top of the service log. HomeLynk stops with a clear message if `HOMELYNK_SECRET_KEY` is missing on a Postgres database, and warns about risky settings such as local uploads on Render.

## Custom domain (later)

The site uses its `onrender.com` address for now. When you add a domain:

1. In the service's **Settings > Custom Domains**, add it and create the DNS records Render shows. Render issues and renews the TLS certificate ([Custom domains](https://render.com/docs/custom-domains); **UNVERIFIED** here).
2. Set `HOMELYNK_PUBLIC_URL=https://www.yourdomain.ca`. Email links, Stripe return pages and the allowed origin for sign-ins follow it. After that, sign-ins on the old `onrender.com` address are refused (the API only accepts changes from the public URL's origin) unless you add it to `HOMELYNK_CORS_ORIGINS`.
3. Re-run `python manage.py stripe-setup --public-url https://www.yourdomain.ca`, which adds a webhook endpoint for the new address and prints its signing secret. Set that secret, then delete the old endpoint in Stripe.
4. Use an email sender on the same domain (`HOMELYNK_EMAIL_FROM`).

Visitors' sessions don't carry over between the two addresses; they sign in again once.

## Run the same image locally

```bash
cp .env.example .env    # set HOMELYNK_SECRET_KEY (python backend/manage.py generate-secret)
docker compose up --build
```

Then open http://localhost:8000. `docker-compose.yml` runs the image with PostgreSQL 16, like Render does.
