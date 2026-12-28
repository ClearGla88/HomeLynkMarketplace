# HomeLynk

A renovation marketplace for Barrie and Simcoe County, Ontario. Homeowners get matched with verified contractors and choose up to three to talk to. General contractors post trade packages and verified sub-trades bid on them. Suppliers place products next to homeowners' budget estimates.

- **Frontend:** React 18, Vite 6, React Router 7, CSS Modules. No UI kit.
- **Backend:** FastAPI, SQLAlchemy 2, Alembic, Pydantic 2. SQLite for local runs, PostgreSQL for production.
- **Accounts:** httpOnly session cookie plus a CSRF token, rate-limited login and forms, password reset by email.
- **Money and messages:** Stripe Checkout for bid credit and Pro Bidder, email (SMTP) and text (Twilio) notifications, S3-compatible storage for uploads. Each has a local stand-in, so the app runs with no outside accounts.

## Run it

You need Python and Node. This build was tested with Python 3.13 and Node 22.

**Backend** (http://127.0.0.1:8000, API docs at http://127.0.0.1:8000/docs):

```bash
cd backend
```

```bash
pip install -r requirements.txt && uvicorn main:app --reload
```

**Frontend** (http://localhost:5173), in a second terminal:

```bash
cd frontend
```

```bash
npm install && npm run dev
```

Vite proxies `/api` and `/uploads` to the backend, so start both. On first start the backend creates `backend/homelynk.db`, applies the database migrations and fills it with sample data. To start over, stop the backend and delete that file.

Out of the box nothing leaves your machine: emails and texts are printed in the backend log, checkout runs on a HomeLynk test page that charges nothing, and uploads are saved in `backend/uploads/`. Public inquiry forms require SMTP and a team email address; otherwise they show an unavailable message. [Going live](#going-live) lists what to switch on.

### Demo accounts

All demo accounts use the password `homelynk-demo`. The login page has one-click buttons for the first four.

| Role | Email | What you can do |
|---|---|---|
| Homeowner | `sam@homelynk.example` | See matched contractors, choose up to three, post projects, notification settings |
| Contractor | `jordan@homelynk.example` | Bid board, place bids from bid credit ($100 demo credit), post trade packages, award bids, homeowner leads, top up, go Pro |
| Supplier | `alex@homelynk.example` | Showcase products in the budget planner, upload photos, see results |
| Admin | `admin@homelynk.example` | Admin console: verification, held packages, leads, payments, outbox, audit log |
| Project manager | `riley@homelynk.example` | See consultation requests |

Sample data and these logins load only into an empty **SQLite** database, unless you set `HOMELYNK_SEED=1`. A Postgres database never gets accounts with a published password by accident.

Other seeded logins (same password): `competitive@`, `northshore@`, `keystone@`, `northline@`, `dario@` and more, all at `homelynk.example`. See `backend/seed.py`.

### Tests

```bash
cd backend
```

```bash
pip install -r requirements-dev.txt && pytest
```

The suite covers pricing (including the design's default figures), auth, matching and contact privacy, bids and awards, the fair-price check, products, uploads and lead forms, cookie sessions and CSRF, cross-site request blocking, password reset, rate limits, email and SMS delivery, unsubscribe links, bid credit, demo and Stripe checkout, S3 uploads, the admin console, launch commands, Render settings and client IPs, and database upgrades.

To run them against Postgres instead of SQLite, point them at an empty test database. They drop and recreate every table in it.

```bash
HOMELYNK_TEST_DATABASE_URL=postgresql://user:password@localhost:5432/homelynk_test pytest
```

GitHub runs the same suite on SQLite and on PostgreSQL 16 for every pull request and every push to `main` (`.github/workflows/ci.yml`). The same workflow builds the frontend and its static prerender, and builds and starts the Docker image that Render deploys.

### Dependencies

`backend/requirements.txt` lists the versions HomeLynk supports. `backend/requirements.lock.txt` pins the exact version of every package, and that file is what the Docker image (and so Render) and the CI workflow install, so a deploy never picks up a release nobody has tested. To change a version, edit `requirements.txt`, then in `backend/` rebuild the lock file with [uv](https://docs.astral.sh/uv/) (`pip install uv`) and run the tests against it:

```bash
uv pip compile requirements.txt --universal --python-version 3.13 --no-header --no-annotate -o requirements.lock.txt
```

```bash
pip install -r requirements.lock.txt -r requirements-dev.txt && pytest
```

Put the four comment lines back at the top of the lock file afterwards. The frontend's exact versions are already pinned by `frontend/package-lock.json`.

## Project tree

```
backend/
  main.py              FastAPI app, CORS, cross-site write blocking, security headers, startup (migrate, seed, flush outbox)
  settings.py          Every HOMELYNK_* setting in one place, with startup warnings for risky combinations
  database.py          Engine, session, declarative base, migrate()
  alembic.ini          Alembic config; migrations/versions/ holds the schema history
  manage.py            migrate | invite-admin | create-admin | generate-secret | stripe-setup | check | send-queued | seed
  ops/                 The launch commands behind manage.py: admin invites, Stripe setup, launch checks
  models.py            User, Project, Match, Bid, Product, Lead, Payment, CreditEntry, Notification, AuditLog
  schemas.py           Pydantic request/response models and validation
  security.py          PBKDF2 password hashing, session/reset/unsubscribe tokens, cookies, CSRF, auth dependencies
  ratelimit.py         Sliding-window rate limits (per IP, per account, per email)
  notifications.py     Outbox: email (console | SMTP) and SMS (console | Twilio), unsubscribe links
  billing.py           Bid credit ledger, checkout (demo | Stripe), subscription lifecycle, webhook handling
  stripe_client.py     Minimal Stripe REST client and webhook signature check
  storage.py           Uploads to local disk or S3-compatible storage
  audit.py             Audit log helper
  pricing.py           Cost tables and calculators (estimate, loan, PM fee, bid fee, fair-price check)
  serializers.py       ORM -> JSON, with the contact-privacy rules
  seed.py              Barrie / Simcoe County sample data
  routers/             auth, projects (+ matching), bids, products, tools, leads, uploads, billing, admin, notifications
  tests/               pytest suite
frontend/
  index.html           Google Fonts: Archivo (width 125, weight 800), Public Sans, IBM Plex Mono
  src/
    App.jsx            Routes
    styles/global.css  Design tokens and base styles
    lib/               api client, auth context, hooks, formatting, option lists
    components/        Nav, Footer, Hero, EyebrowLabel, StepList, Card, FormField, PricingCard,
                       EstimateCard, Calculator, Button, Photo, LeadForm, Chips, CheckList,
                       Segmented, SectionHeader, layouts/PublicLayout, layouts/AppShell
    pages/             Home, Budget, Financing, ProjectManagers, SubTradeBids, Suppliers, Login,
                       Password (forgot / reset), Checkout (demo checkout / payment return), NotFound
    pages/app/         HomeownerDashboard, ContractorDashboard, SupplierDashboard, PmDashboard, AdminDashboard,
                       Billing, NotificationSettings
  public/photos/       Drop-in photos (see below)
docs/design-differences.md   Where the build differs from the design screenshots, and why
```

## Pages

| Route | Page |
|---|---|
| `/` | Homeowners: hero with sample match, how it works, categories, for contractors (`/#contractors`), verification, early-access form (`/#get-matched`) |
| `/budget` | Member-only budget planner: live estimate, financing the gap, sponsored suppliers, hidden costs, where the numbers come from |
| `/financing` | Payment calculator, four ways to finance, lender placements, "Talk to a financing partner" form |
| `/project-managers` | Two ways to use HomeLynk, fee calculator, what's included, who it's for, consultation form |
| `/sub-trade-bids` | Trades portal: how bidding works, pay per bid or Pro Bidder, fair-price check, trades, both sides, early-access form |
| `/suppliers` | Placements, the sponsored estimate mock, advertising rules, categories, placement inquiry form |
| `/login` | Log in, create an account, demo accounts, "Forgot password?" |
| `/privacy`, `/terms`, `/contact` | Privacy policy, terms of use, and contact form |
| `/forgot-password`, `/reset-password` | Email a reset link; choose a new password (signs out every other session) |
| `/billing/checkout`, `/billing/return` | Demo checkout page (no card); where Stripe sends the browser back after paying |
| `/app/homeowner` | My projects, find more matches as contractors join, choose contractors, post a project, settings (contact details, email and text preferences) |
| `/app/contractor` | Find work (bid board), post a package, my packages, my bids, homeowner leads, plan and profile (bid credit, top-ups, Pro Bidder, credit and payment history, verification, notifications) |
| `/app/supplier` | Showcase (add, pause, remove products with live preview), results, account and notifications |
| `/app/pm` | Consultation requests |
| `/app/admin` | Overview, users and verification, held packages, leads (with CSV export), payments, email and text outbox, audit log |

## Photos

The design uses photographs. They aren't bundled: the originals weren't available to this build. Every photo area renders an art-directed placeholder until you add a file. Drop a JPG with the matching name into `frontend/public/photos/` and it appears automatically, no code change needed.

| File | Where it shows | Subject in the design |
|---|---|---|
| `home-hero.jpg` | Home hero background | Dark modern house exterior at dusk |
| `kitchen-feature.jpg` | Home, "Matched with contractors" | Bright white kitchen with a marble island |
| `category-kitchens.jpg` | Home category card | Kitchen |
| `category-bathrooms.jpg` | Home category card | Bathroom with freestanding tub |
| `category-basements.jpg` | Home category card | Finished basement |
| `category-decks.jpg` | Home category card | Deck among trees |
| `contractor-hands.jpg` | Home, for contractors | Hands planing a board, sawdust |
| `budget-hero.jpg` | Budget hero | Bright living room |
| `financing-hero.jpg` | Financing hero | Couple at a kitchen table |
| `pm-hero.jpg` | Project managers hero | Contractor and client on site |
| `trades-hero.jpg` | Sub-trade bids hero | Framing crew on a roof |
| `trade-electrical.jpg` | Trade card | Electrician at a panel |
| `trade-plumbing.jpg` | Trade card | Plumber at work |
| `trade-framing.jpg` | Trade card | Framer on a wall |
| `suppliers-hero.jpg` | Suppliers hero | Stacked lumber |
| `product-cabinets.jpg`, `product-countertops.jpg`, `product-appliances.jpg` | Suppliers estimate mock | Product thumbnails |

If you use Unsplash photos, credit them (the design's footer said "Photos via Unsplash"): add the line back in `frontend/src/components/Footer.jsx`.

## API

All JSON. Interactive docs: `/docs`.

**Browsers** sign in with `POST /api/auth/login` or `/api/auth/signup`. The server sets an httpOnly `homelynk_session` cookie and a readable `homelynk_csrf` cookie, and returns the same CSRF token in the response. Every POST, PATCH or DELETE must echo it in an `X-CSRF-Token` header (the frontend does this for you; `GET /api/auth/csrf` issues a fresh one). Requests whose `Origin` header names a site that isn't allowed are refused.

**Scripts and other API clients** call `POST /api/auth/token` and send `Authorization: Bearer <access_token>`. Bearer requests skip the CSRF check.

| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/api/auth/signup` | anyone | Create an account (`role`: homeowner, contractor, supplier) and sign in |
| POST | `/api/auth/login` | anyone | Sign in with a session cookie |
| POST | `/api/auth/token` | anyone | Get a bearer token instead of a cookie |
| POST | `/api/auth/logout` | signed in | Clear the session cookie |
| GET | `/api/auth/session` | anyone | `{user}`, or `{user: null}` when signed out (never a 401) |
| GET | `/api/auth/csrf` | anyone | Issue or return the CSRF token |
| GET | `/api/auth/marketing` | anyone | Mailing address shown beside optional marketing consent, if configured |
| POST | `/api/auth/password/forgot` | anyone | Email a one-hour, single-use reset link (same answer whether or not the account exists) |
| POST | `/api/auth/password/reset` | anyone with a link | Set a new password, sign out other sessions, sign in |
| GET / PATCH | `/api/auth/me` | signed in | Read or update your profile and `notify_email` / `notify_sms` (service profile: contractors only) |
| GET | `/api/projects?scope=mine\|board\|leads` | signed in | Your projects; the bid board; homeowner leads matched to you |
| POST | `/api/projects` | homeowner or contractor | Post a project (`kind: homeowner`) or trade package (`kind: trade_package`, runs the fair-price check) |
| GET / PATCH / DELETE | `/api/projects/{id}` | owner (GET: also permitted contractors) | Read, edit, close/re-open, delete |
| GET / POST | `/api/projects/{id}/match` | homeowner owner | Interested and chosen contractors; invite more (invited contractors get an email and, if they opted in, a text) |
| POST | `/api/projects/{id}/match/interest` | invited contractor | Show interest for free; include `expected_fee` to accept the displayed lead fee if selected |
| POST / DELETE | `/api/projects/{id}/match/{contractor_id}/choose` | homeowner owner | Choose (max 3) or un-choose a contractor; contact details are available to chosen contractors after any lead fee is paid |
| POST | `/api/projects/{id}/match/pay` | chosen contractor | Pay the accepted lead fee from credit and unlock contact details |
| POST | `/api/projects/{id}/flag` | contractor | Flag a package for review; a confirmed low price returns eligible bid fees as credit |
| GET | `/api/bids` / `/api/bids?project_id=` | contractor | Your bids / bids on your package |
| POST | `/api/bids` | contractor | Bid on a package. The fee comes out of bid credit; `402` if the credit doesn't cover it |
| POST | `/api/bids/{id}/award` | package owner | Award; other bids are declined; every bidder is notified |
| DELETE | `/api/bids/{id}` | bidder | Withdraw an open bid (the fee isn't refunded) |
| GET | `/api/bids/fee?value=&plan=`, `/api/bids/pricing` | anyone | Bid fee quote; pricing table |
| GET | `/api/billing` | contractor | Plan, bid credit, credit ledger, payments |
| POST | `/api/billing/topup` | contractor | `{amount: 50\|100\|250}`; returns a `checkout_url` |
| POST | `/api/billing/subscribe` | contractor | `{interval: month\|year}` for Pro Bidder; returns a `checkout_url` |
| POST | `/api/billing/cancel` | contractor | Cancel Pro Bidder (Stripe: at the end of the paid period) |
| POST | `/api/billing/portal` | contractor | Stripe billing portal link (card, invoices) |
| GET | `/api/billing/payments/{id}` | the payer | Payment status; asks Stripe if the webhook hasn't arrived yet |
| POST | `/api/billing/stripe/webhook` | Stripe | Signed webhook (see [Payments](#payments-stripe)) |
| GET / POST | `/api/notifications/unsubscribe?token=`, `/api/notifications/unsubscribe-lead?token=` | link in an email | Confirmation page / unsubscribe for accounts and email sign-ups (also RFC 8058 one-click) |
| GET | `/api/products?project_type=&scope=public\|mine` | anyone / supplier | Sponsored products for the planner; your products with stats |
| POST / PATCH / DELETE | `/api/products[/{id}]` | supplier | Add, edit, pause/show, remove |
| POST | `/api/products/{id}/click` | anyone | Count a "View offer" click |
| GET | `/api/estimate/options` | signed in | Planner inputs, defaults, rate table (the budget planner is for members) |
| POST | `/api/estimate` | signed in | `{project_type, sqft, finish, region}` (plus optional `extras`, `contingency_pct`, `include_hst`, `budget`, `rate`, `years`) returns `{low, high, monthly, ...}` |
| POST | `/api/financing/calc` | anyone | `{amount, rate, years}` returns monthly payment, total interest, total cost |
| POST | `/api/pm/fee` | anyone | Project-management fee for a construction cost |
| POST | `/api/leads` | anyone | Form submissions (consent required; SMTP and team address required; reports delivery failures) |
| GET | `/api/leads` | pm | Consultation requests |
| POST | `/api/uploads` | signed in | Image upload (PNG, JPG, WebP, GIF; 5 MB max; checked by file signature) |
| GET | `/api/admin/summary` | admin | Counts for the overview |
| GET / POST / PATCH | `/api/admin/users[/{id}]` | admin | Search accounts; add staff (pm, admin); set badges and insurance, WSIB and licence expiry; turn accounts off or on |
| POST | `/api/admin/users/{id}/credits` | admin | Add or remove bid credit, with a reason |
| GET / POST | `/api/admin/packages`, `…/{id}/approve`, `…/{id}/confirm-low-price`, `…/{id}/close` | admin | Review held trade packages and confirm low prices |
| GET | `/api/admin/leads`, `/api/admin/leads.csv` | admin | All form submissions; CSV export |
| GET | `/api/admin/payments`, `/api/admin/audit` | admin | Payments; audit log |
| GET / POST | `/api/admin/notifications`, `…/{id}/retry`, `…/send-queued` | admin | Email and text outbox; retry failures |

### Rate limits

Over a limit, the API answers `429` with a `Retry-After` header and a plain-English message.

| What | Limit |
|---|---|
| Log in (`/login`, `/token`) | 10 a minute per IP, and 10 failed attempts per account per 15 minutes |
| Sign up | 10 an hour per IP |
| Forgot password | 5 an hour per IP; 3 emails an hour per address (silently) |
| Reset password | 10 an hour per IP |
| Public forms (`/api/leads`) | 10 an hour per IP |
| Post a project or package | 30 an hour per account |
| Place a bid | 60 an hour per account |
| Add a product; upload an image | 60 and 30 an hour per account |
| Start a checkout | 20 an hour per account |
| Product clicks; impressions | 60 an hour per IP; impressions count at most 30 an hour per IP |

The counters live in memory, so each backend process counts on its own and a restart resets them. That's fine on one server. With several processes or servers, also limit at your proxy or move the counters to a shared store such as Redis.

## Configuration

The backend reads environment variables; it doesn't load `.env` files itself. Set them in your host's dashboard, your process manager or your shell. On startup the backend logs a warning for risky combinations (no secret key, SMTP without a mailing address, Stripe without a webhook secret, and so on).

**Core**

| Variable | Default | Notes |
|---|---|---|
| `HOMELYNK_SECRET_KEY` | development key, SQLite only | **Set this before deploying.** Signs sessions and reset and unsubscribe links. With a PostgreSQL database the app refuses to start without it. `python manage.py generate-secret` prints one. Changing it signs everyone out and breaks old unsubscribe links. |
| `HOMELYNK_DATABASE_URL` | `sqlite:///backend/homelynk.db` | Postgres: `postgresql://user:password@host:5432/homelynk` (`postgres://` URLs from hosting dashboards work too) |
| `HOMELYNK_PUBLIC_URL` | `RENDER_EXTERNAL_URL` on Render, else `http://localhost:5173` | The site's address, with no trailing slash. Used in email links, checkout return pages, the Stripe webhook address and the secure-cookie default. |
| `HOMELYNK_CORS_ORIGINS` | `http://localhost:5173,…:4173` | Comma-separated. The public URL's origin is always allowed. |
| `HOMELYNK_AUTO_MIGRATE` | `1` | Apply migrations on startup. With several servers, set `0` and run `python manage.py migrate` in your deploy step instead. |
| `HOMELYNK_SEED` | `1` on SQLite, `0` otherwise | Sample data and demo logins on an empty database |
| `HOMELYNK_TOKEN_TTL_HOURS` | `168` | Session lifetime |
| `HOMELYNK_PBKDF2_ITERATIONS` | `600000` | Password hashing cost |
| `HOMELYNK_COOKIE_SECURE` | on when the public URL is `https://` | Send cookies only over HTTPS |
| `HOMELYNK_COOKIE_SAMESITE` | `lax` | `lax`, `strict` or `none` (`none` needs `HOMELYNK_COOKIE_SECURE=1`) |
| `HOMELYNK_RATE_LIMITS` | `1` | `0` turns rate limiting off (tests, load testing) |

**Email and texts**

| Variable | Default | Notes |
|---|---|---|
| `HOMELYNK_EMAIL_BACKEND` | `console` | `console` prints emails to the log; `smtp` sends them |
| `HOMELYNK_EMAIL_FROM` | `HomeLynk <no-reply@homelynk.example>` | Use an address on a domain with SPF, DKIM and DMARC set up |
| `HOMELYNK_SMTP_HOST`, `HOMELYNK_SMTP_PORT` | none, `587` | Any SMTP provider (Postmark, SendGrid, Amazon SES, Mailgun, your own) |
| `HOMELYNK_SMTP_USER`, `HOMELYNK_SMTP_PASSWORD` | none | |
| `HOMELYNK_SMTP_SECURITY` | `starttls` | `starttls` (port 587), `ssl` (port 465) or `none` |
| `HOMELYNK_MAILING_ADDRESS` | none | Business mailing address shown with marketing consent and printed in email footers. Marketing opt-in and early-access email sign-ups are unavailable until set. |
| `HOMELYNK_TEAM_EMAIL` | none | Aric's address until the domain email is ready. Required with SMTP for public forms; also used as the reply-to address. |
| `HOMELYNK_SMS_BACKEND` | `console` | `console` prints texts to the log; `twilio` sends them |
| `HOMELYNK_TWILIO_ACCOUNT_SID`, `HOMELYNK_TWILIO_AUTH_TOKEN`, `HOMELYNK_TWILIO_FROM` | none | `FROM` is your Twilio number in `+1…` form |

**Payments**

| Variable | Default | Notes |
|---|---|---|
| `HOMELYNK_PAYMENTS_PROVIDER` | `demo` | `demo` uses the built-in test checkout; `stripe` takes real payments |
| `HOMELYNK_HOMEOWNER_LEAD_FEE` | unset | Whole-dollar fee charged only when selected. New interest is disabled until set; `0` explicitly makes leads free. |
| `HOMELYNK_STRIPE_SECRET_KEY` | none | `sk_test_…` while testing, `sk_live_…` in production |
| `HOMELYNK_STRIPE_WEBHOOK_SECRET` | none | `whsec_…` from the webhook endpoint |
| `HOMELYNK_STRIPE_PRICE_PRO_MONTHLY`, `HOMELYNK_STRIPE_PRICE_PRO_YEARLY` | none | Price IDs (`price_…`) for Pro Bidder |
| `HOMELYNK_STRIPE_TAX_RATE_ID` | none | Optional tax rate (`txr_…`), for example 13% Ontario HST, added to every checkout |

**Uploads**

| Variable | Default | Notes |
|---|---|---|
| `HOMELYNK_STORAGE_BACKEND` | `local` | `local` saves to disk and serves `/uploads/`; `s3` uses S3 or an S3-compatible store (Cloudflare R2, DigitalOcean Spaces, Backblaze B2, MinIO) |
| `HOMELYNK_UPLOAD_DIR` | `backend/uploads` | Local storage folder |
| `HOMELYNK_S3_BUCKET`, `HOMELYNK_S3_REGION` | none | |
| `HOMELYNK_S3_ENDPOINT_URL` | AWS | Set for non-AWS stores |
| `HOMELYNK_S3_PREFIX` | `uploads/` | Key prefix |
| `HOMELYNK_S3_PUBLIC_BASE_URL` | none | Public URL that serves the bucket (CDN or public bucket URL). Image URLs are built from it. |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | none | Read by boto3 in the usual way (or use an instance role) |

**Frontend build**

| Variable | Default | Notes |
|---|---|---|
| `VITE_API_URL` | same origin | API base URL when the API is on another host (see [Hosting and cookies](#hosting-and-cookies)) |
| `VITE_API_PROXY` | `http://127.0.0.1:8000` | Dev server proxy target |
| `VITE_SHOW_DEMO` | shown | `false` hides the demo-account buttons. Do this in production. The Docker image builds with `false`. |
| `VITE_BASE_PATH` | `/` | Serve the frontend from a sub-path, such as `/HomeLynkMarketplace/` for a GitHub Pages copy. Leave it unset for Docker and Render. |

**Deploy**

| Variable | Default | Notes |
|---|---|---|
| `HOMELYNK_FRONTEND_DIST` | unset | Folder holding the built frontend. When set, the backend serves the site and the API from one address. The Docker image sets it. |
| `HOMELYNK_BOOTSTRAP_ADMIN_EMAIL`, `HOMELYNK_BOOTSTRAP_ADMIN_NAME` | unset | When there is no active admin, startup creates this one and emails a set-password link. With console email it creates the account without a link (see [First admin](#first-admin)). It never changes an existing account and does nothing once an admin exists. |
| `HOMELYNK_CONSOLE_HIDE_LINKS` | on for Render, off elsewhere | With console email, replace the tokens in reset, invite and unsubscribe links with `[hidden]` in the log, so nobody who reads the log can use them. |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Read by uvicorn: which proxies may report the client's address. `render.yaml` sets `*`. |

## Going live

### On Render (recommended)

`render.yaml` is a Render Blueprint. It creates one Docker web service (Starter, $7 a month) and a PostgreSQL 16 database (basic-256mb, about $6 a month plus storage) in Ohio, Render's closest region to Ontario. Render has no Canadian region, so the data is stored in the United States; the privacy policy has to say so. In the Render Dashboard choose **New > Blueprint**, then this repository and `main`. [docs/deploy/render.md](docs/deploy/render.md) walks through every step, variable and cost, with sources.

The site and the API share one address (`https://<name>.onrender.com`), which the session cookie needs. Per-IP rate limits on Render count Cloudflare's `CF-Connecting-IP` header, because a caller can prepend addresses to `X-Forwarded-For`.

### One service with Docker

The `Dockerfile` builds the frontend (demo buttons hidden) and serves it and the API from one address on port 8000, or `$PORT` if set. `/api/health` checks the database and answers `503` when it can't reach it.

```bash
docker build -t homelynk .
```

```bash
docker run -p 8000:8000 -e HOMELYNK_DATABASE_URL=postgresql://user:password@host:5432/homelynk -e HOMELYNK_SECRET_KEY=change-me homelynk
```

Locally with PostgreSQL 16 through docker compose (http://localhost:8000). Copy `.env.example` to `.env` and set `HOMELYNK_SECRET_KEY` first:

```bash
docker compose up --build
```

### Database: PostgreSQL

1. Create a database and a user for HomeLynk.
2. Set `HOMELYNK_DATABASE_URL`. Migrations run on startup, or set `HOMELYNK_AUTO_MIGRATE=0` and run them yourself:

```bash
cd backend && python manage.py migrate
```

3. Create your first admin (next section).
4. Add more staff from **Admin → Users & verification → Add a staff account**. Public sign-up can only create homeowner, contractor and supplier accounts.

To change the schema later: edit `models.py`, run `alembic revision --autogenerate -m "what changed"` in `backend/`, review the file it writes, and commit it. A first-release SQLite database is detected and upgraded in place.

### First admin

```bash
cd backend && python manage.py invite-admin you@example.com "Your Name"
```

This creates the admin and emails a link to choose a password. The link works once, within 72 hours; nobody else types or sees the password. Run the command again for a fresh link. If email isn't set up yet, add `--print-link` to print the link instead (anyone with it can set the password until it's used). On Render, run it from the service's **Shell** tab.

If the address already has a homeowner, contractor or supplier account, the command makes it an admin, signs it out everywhere and turns off its old password. Sign-up doesn't prove anyone owns an email address, so a password set by whoever registered first must not open an admin account. The emailed link sets a new password.

No shell on your host? Set `HOMELYNK_BOOTSTRAP_ADMIN_EMAIL` (and optionally `HOMELYNK_BOOTSTRAP_ADMIN_NAME`) and restart. If there is no active admin, startup creates one and emails the link. With the console email backend it creates the account but makes no link, because the link would only go to the server log, where anyone who can read the log could use it. Then set up SMTP and use **Forgot password**, or run `invite-admin` with `--print-link` from a shell.

`python manage.py generate-secret` prints a value for `HOMELYNK_SECRET_KEY`. Changing it later signs everyone out.

### Hosting and cookies

Serve the frontend and the API from the **same site**: for example `https://homelynk.ca` with the API under `/api`, or `https://app.homelynk.ca` and `https://api.homelynk.ca`. The Docker image and Render do this already. The session cookie is `SameSite=Lax`, which browsers don't send on cross-site requests. If the API must live on an unrelated domain, set `HOMELYNK_COOKIE_SAMESITE=none` and `HOMELYNK_COOKIE_SECURE=1`, add the frontend's origin to `HOMELYNK_CORS_ORIGINS`, and build the frontend with `VITE_API_URL`. Some browsers block third-party cookies regardless, so same-site is strongly preferred.

GitHub Pages can't run the app: it serves static files only, so sign-in, bids and payments have nowhere to go. With "Deploy from a branch", Pages also publishes every file in the branch as a web page, source code included, even when the repository is private. Turn it off under **Settings → Pages**, or set the source to **GitHub Actions** and publish only a page that links to the real site.

Behind any other proxy or load balancer, start uvicorn with `--proxy-headers --forwarded-allow-ips` set to your proxy's address, so rate limits see the real client IP.

### Email (SMTP)

1. Pick a provider and verify your sending domain there (SPF, DKIM, DMARC). Render blocks outgoing port 25 on every plan; use 587 or 465.
2. Set `HOMELYNK_EMAIL_BACKEND=smtp`, the `HOMELYNK_SMTP_*` values, `HOMELYNK_EMAIL_FROM` and `HOMELYNK_MAILING_ADDRESS`.
3. Optional account notifications and early-access or marketing opt-in receipts include unsubscribe links and `List-Unsubscribe` headers. Required emails (password resets, admin invites and payment receipts) are still sent after someone unsubscribes. Lead-form confirmations include an unsubscribe link when the person opted into updates or signed up for early access. Whether every transactional message needs one under CASL is an open question for counsel ([decisions memo](docs/launch/decisions.md), item 5).

Early-access consent covers only launch and early-access messages; bidding early-access consent covers sub-trade bidding messages. It is not consent for general offers. Any future marketing sender must check the recorded consent version and timestamp, respect later unsubscribes, and exclude older records without documented consent. There is no bulk marketing sender in this app; have counsel review the consent and legal copy before launch.

Emails and texts go into an outbox table first and are sent right after the request finishes. A message that fails stays there with its error: retry it from **Admin → Outbox**, or run this on a schedule as a safety net:

```bash
cd backend && python manage.py send-queued
```

### Texts (Twilio)

Set `HOMELYNK_SMS_BACKEND=twilio` and the three `HOMELYNK_TWILIO_*` values. Texts go only to people who turned them on and gave a mobile number: new leads, chosen leads and won bids. Ten-digit Canadian numbers are converted to `+1` form.

### Payments (Stripe)

With `HOMELYNK_STRIPE_SECRET_KEY` set (start with an `sk_test_` key):

```bash
cd backend && python manage.py stripe-setup --public-url https://your-site.example --tax-rate
```

It shows which Stripe account the key belongs to and asks before changing anything. Then it creates only what's missing:
- the Pro Bidder product;
- the $79 a month and $790 a year CAD prices;
- the webhook endpoint for the six events HomeLynk handles;
- with `--tax-rate`, a 13% Ontario HST rate. Get tax advice on what you charge.

It's safe to run again. It never changes an existing price; if one differs, it stops and says how. Live keys need `--live`, and `--dry-run` only reads. `--public-url` must be exactly the site's address, the same value as `HOMELYNK_PUBLIC_URL`.

It prints the environment variables to set. Copy the webhook signing secret right away: Stripe shows it only when the endpoint is created. One step is left to do by hand: open the customer portal settings in the Stripe Dashboard (https://dashboard.stripe.com/test/settings/billing/portal, and later the same page in live mode) and click **Save**. Then set `HOMELYNK_PAYMENTS_PROVIDER=stripe` and run `python manage.py check stripe`.

For local testing, `--public-url http://localhost:8000` skips the webhook. Forward events with the Stripe CLI and use the signing secret it prints:

```bash
stripe listen --forward-to localhost:8000/api/billing/stripe/webhook
```

How money moves: top-ups of $50, $100 or $250 become bid credit. Each bid's fee (by contract value, or the Pro Bidder rate) comes out of that credit when the bid is placed, and a bid the credit can't cover is refused with `402`. When a package is held as low-balled, its bid fees go back to the bidders as credit. Pro Bidder starts when Stripe confirms the first payment and ends at the close of the paid period after a cancel. Every change to a balance is a ledger entry, and webhook handling is idempotent, so a repeated event never grants credit twice.

### Uploads (S3)

Create a bucket, make its objects readable through a CDN or public bucket URL, and set `HOMELYNK_STORAGE_BACKEND=s3`, `HOMELYNK_S3_BUCKET`, `HOMELYNK_S3_PUBLIC_BASE_URL` (plus `HOMELYNK_S3_ENDPOINT_URL` for non-AWS stores) and the AWS credentials. Images already on local disk aren't moved; copy `backend/uploads/` into the bucket under the same prefix when you switch.

### Launch checks

Run these on the deployed server after you connect each service, and again whenever you change a key. Each check uses the real service.

| Check | What it does |
|---|---|
| `email` | Sends one real email ("HomeLynk test email") through SMTP, via the outbox. |
| `sms` | Sends one real text through Twilio: "HomeLynk: test text from the launch checks." |
| `stripe` | Read-only. Checks the key's mode (test or live), the account, both Pro Bidder prices, a webhook endpoint at `HOMELYNK_PUBLIC_URL` + `/api/billing/stripe/webhook` sending all six events, the `whsec_` signing secret and the tax rate. Nothing is created or charged. |
| `s3` | Uploads a tiny file under `HOMELYNK_S3_PREFIX` + `launch-checks/`, reads it back from `HOMELYNK_S3_PUBLIC_BASE_URL`, then deletes it. |

Each check reports **pass**, **fail** with the reason, or **skipped** when the service is still on its development stand-in. Secrets never appear in the output.

In the admin console, **Admin → Launch checks** has a **Run check** button for each service. The test email and text go to your own address and phone unless you type another. Every run is written to the audit log (`check.run`, address masked), and each admin can run 20 checks an hour.

From the command line (in `backend/`), which exits 1 if any check fails:

```bash
python manage.py check all --email-to you@example.com --sms-to 705-555-0123
```

Then make a Stripe test purchase (test keys only):
1. As a contractor, top up $50 and start Pro Bidder monthly with the test card 4242 4242 4242 4242 (any future expiry, any CVC).
2. Confirm the credit appears and the plan shows Pro, then cancel Pro Bidder.
3. Check **Admin → Payments**.
4. In the Stripe Dashboard, confirm the webhook's recent deliveries succeeded. The check can't test the signing secret itself.

### Test live services before launch

The automated tests use stand-ins for SMTP, Twilio, Stripe and S3. Before launch, send one real email and one real text, run a Stripe test-mode top-up and subscription with the webhook connected, and upload one image to the real bucket.

## Verify before launch

These are placeholders or need a human decision. They are marked `[verify]` in the code.

The [launch decisions memo](docs/launch/decisions.md) covers each one with sources, a recommendation and the code changes it needs, plus a launch checklist. Draft [bid credit terms](docs/legal/bid-credit-terms.md) and a draft [privacy policy](docs/legal/privacy-policy.md) are ready for review by an Ontario lawyer. They are drafts, not legal advice, and some of their promises need code changes first (listed at the end of the memo).

1. **Cost tables** in `backend/pricing.py`. The per-square-foot ranges, add-on amounts and trade floor rates are planning placeholders chosen so the defaults reproduce the design's figures ($57,000–$83,000 for a 900 sq ft mid-range basement, $348/month, $464/month, $34,000–$66,000 kitchen) at the 15% default cushion from Aric's spec. Replace them with sourced, dated cost data.
2. **Project-management fee.** The brief said "10% of the first $20,000, 5% after [verify]". The design shows 15% and 10%, and its $7,000 example only works at those rates. The build uses 15% / 10% (`PM_FIRST_RATE`, `PM_REST_RATE`).
3. **Bid fees.** Aric's spec sets $10 / $25 / $49 / $95 by contract value, and Pro Bidder at $79/month or $790/year with no fee up to $25,000, then $25 and $48 (`PAY_PER_BID_TIERS`, `PRO_*`). The design screenshots showed $99 for the top tier.
4. **Sample businesses.** Seed names come from the design (Competitive Renovations, North Shore Basements, Allandale Carpentry and others). If any are real companies, get permission before showing them with sample stats, or rename them.
5. **Legal and regulatory copy.** ESA and TSSA licensing, the 10% holdback under Ontario's Construction Act, WSIB clearance liability for sub-trades, and the CASL-style consent checkboxes should be reviewed by counsel.
6. **Bid credit and subscription terms.** Decide and publish whether unused bid credit can be refunded and whether it expires (the build never expires it), whether Pro Bidder renews automatically (it does, through Stripe, until cancelled), and how HST applies. Pro Bidder at $790 a year is "two months free" against $79 a month; confirm that price. Drafted in [docs/legal/bid-credit-terms.md](docs/legal/bid-credit-terms.md); memo items 9 to 14.
7. **Privacy policy.** HomeLynk now stores email and text delivery records, payment records (no card numbers; Stripe holds those) and an audit log. Describe them, and how long you keep them, in a privacy policy that meets PIPEDA. Drafted in [docs/legal/privacy-policy.md](docs/legal/privacy-policy.md); memo items 15 to 20.

## Not built yet

- **Shared rate limits.** Limits are counted per process (see [Rate limits](#rate-limits)).
- **Refunds from the console.** Refund a payment in Stripe, then remove the credit in **Admin → Users & verification** with a reason. A Stripe refund doesn't change HomeLynk's records by itself.
- **Document uploads for verification.** Contractors email their insurance, WSIB and licence documents; an admin checks them and sets badges and expiry dates. Those badges hide themselves when the date passes.
- **Two-factor sign-in** for admin accounts.
