# HomeLynk (HomeLink)

A renovation marketplace for Barrie and Simcoe County, Ontario. Homeowners get matched with verified contractors and choose up to three to talk to. General contractors post trade packages and verified sub-trades bid on them. Suppliers place products next to homeowners' budget estimates.

- **Frontend:** React 18, Vite 6, React Router 6, CSS Modules. No UI kit.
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

Out of the box nothing leaves your machine: emails and texts are printed in the backend log, checkout runs on a HomeLink test page that charges nothing, and uploads are saved in `backend/uploads/`. [Going live](#going-live) lists what to switch on.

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

79 tests cover the pricing math (the defaults reproduce the figures in the design), auth, matching and contact privacy, bids and awards, the fair-price check, products, uploads and lead forms, plus: cookie sessions and CSRF, cross-site request blocking, password reset, rate limits, email and SMS sending (SMTP and Twilio against fakes), unsubscribe links, bid credit and the 402 when it runs out, demo and Stripe checkout (signed webhooks, idempotency, subscription cancel), S3 uploads (against `moto`), the admin console, and upgrading a first-release database.

To run them against Postgres instead of SQLite, point them at an empty test database. They drop and recreate every table in it.

```bash
HOMELYNK_TEST_DATABASE_URL=postgresql://user:password@localhost:5432/homelynk_test pytest
```

The suite passed on SQLite and on PostgreSQL 16 for this release.

## Project tree

```
backend/
  main.py              FastAPI app, CORS, cross-site write blocking, security headers, startup (migrate, seed, flush outbox)
  settings.py          Every HOMELYNK_* setting in one place, with startup warnings for risky combinations
  database.py          Engine, session, declarative base, migrate()
  alembic.ini          Alembic config; migrations/versions/ holds the schema history
  manage.py            migrate | create-admin | send-queued | seed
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
  index.html           Google Fonts: Archivo Black, Inter, IBM Plex Mono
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
| `/budget` | Budget planner: live estimate, financing the gap, sponsored suppliers, hidden costs, where the numbers come from |
| `/financing` | Payment calculator, four ways to finance, lender placements, "Talk to a financing partner" form |
| `/project-managers` | Two ways to use HomeLink, fee calculator, what's included, who it's for, consultation form |
| `/sub-trade-bids` | Trades portal: how bidding works, pay per bid or Pro Bidder, fair-price check, trades, both sides, early-access form |
| `/suppliers` | Placements, the sponsored estimate mock, advertising rules, categories, placement inquiry form |
| `/login` | Log in, create an account, demo accounts, "Forgot password?" |
| `/forgot-password`, `/reset-password` | Email a reset link; choose a new password (signs out every other session) |
| `/billing/checkout`, `/billing/return` | Demo checkout page (no card); where Stripe sends the browser back after paying |
| `/app/homeowner` | My projects, choose contractors, post a project, settings (contact details, email and text preferences) |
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
| POST | `/api/auth/password/forgot` | anyone | Email a one-hour, single-use reset link (same answer whether or not the account exists) |
| POST | `/api/auth/password/reset` | anyone with a link | Set a new password, sign out other sessions, sign in |
| GET / PATCH | `/api/auth/me` | signed in | Read or update your profile and `notify_email` / `notify_sms` (service profile: contractors only) |
| GET | `/api/projects?scope=mine\|board\|leads` | signed in | Your projects; the bid board; homeowner leads matched to you |
| POST | `/api/projects` | homeowner or contractor | Post a project (`kind: homeowner`) or trade package (`kind: trade_package`, runs the fair-price check) |
| GET / PATCH / DELETE | `/api/projects/{id}` | owner (GET: also permitted contractors) | Read, edit, close/re-open, delete |
| GET / POST | `/api/projects/{id}/match` | homeowner owner | Interested and chosen contractors; invite more (invited contractors get an email and, if they opted in, a text) |
| POST | `/api/projects/{id}/match/interest` | invited contractor | Show interest (free; the homeowner is emailed) |
| POST / DELETE | `/api/projects/{id}/match/{contractor_id}/choose` | homeowner owner | Choose (max 3) or un-choose a contractor (the contractor is sent the homeowner's contact details) |
| POST | `/api/projects/{id}/flag` | contractor | Flag a package; three flags hold it and refund bid fees to bid credit |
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
| GET / POST | `/api/notifications/unsubscribe?token=` | link in an email | Confirmation page / unsubscribe (also RFC 8058 one-click) |
| GET | `/api/products?project_type=&scope=public\|mine` | anyone / supplier | Sponsored products for the planner; your products with stats |
| POST / PATCH / DELETE | `/api/products[/{id}]` | supplier | Add, edit, pause/show, remove |
| POST | `/api/products/{id}/click` | anyone | Count a "View offer" click |
| GET | `/api/estimate/options` | anyone | Planner inputs, defaults, rate table |
| POST | `/api/estimate` | anyone | `{project_type, sqft, finish, region}` (plus optional `extras`, `contingency_pct`, `include_hst`, `budget`, `rate`, `years`) returns `{low, high, monthly, ...}` |
| POST | `/api/financing/calc` | anyone | `{amount, rate, years}` returns monthly payment, total interest, total cost |
| POST | `/api/pm/fee` | anyone | Project-management fee for a construction cost |
| POST | `/api/leads` | anyone | Form submissions (consent required; bot honeypot; the person gets a receipt and the team an alert) |
| GET | `/api/leads` | pm | Consultation requests |
| POST | `/api/uploads` | signed in | Image upload (PNG, JPG, WebP, GIF; 5 MB max; checked by file signature) |
| GET | `/api/admin/summary` | admin | Counts for the overview |
| GET / POST / PATCH | `/api/admin/users[/{id}]` | admin | Search accounts; add staff (pm, admin); set badges, insurance and WSIB expiry; turn accounts off or on |
| POST | `/api/admin/users/{id}/credits` | admin | Add or remove bid credit, with a reason |
| GET / POST | `/api/admin/packages`, `…/{id}/approve`, `…/{id}/close` | admin | Review held trade packages |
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
| `HOMELYNK_SECRET_KEY` | development key (logged warning) | **Set this before deploying.** Signs sessions and reset and unsubscribe links. Changing it signs everyone out and breaks old unsubscribe links. |
| `HOMELYNK_DATABASE_URL` | `sqlite:///backend/homelynk.db` | Postgres: `postgresql://user:password@host:5432/homelynk` (`postgres://` URLs from hosting dashboards work too) |
| `HOMELYNK_PUBLIC_URL` | `http://localhost:5173` | The site's address. Used in email links, checkout return pages and the secure-cookie default. |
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
| `HOMELYNK_EMAIL_FROM` | `HomeLink <no-reply@homelynk.example>` | Use an address on a domain with SPF, DKIM and DMARC set up |
| `HOMELYNK_SMTP_HOST`, `HOMELYNK_SMTP_PORT` | none, `587` | Any SMTP provider (Postmark, SendGrid, Amazon SES, Mailgun, your own) |
| `HOMELYNK_SMTP_USER`, `HOMELYNK_SMTP_PASSWORD` | none | |
| `HOMELYNK_SMTP_SECURITY` | `starttls` | `starttls` (port 587), `ssl` (port 465) or `none` |
| `HOMELYNK_MAILING_ADDRESS` | none | Printed in every email footer. CASL requires a mailing address in commercial email. |
| `HOMELYNK_TEAM_EMAIL` | none | Where new form submissions are sent. Leave empty for no alerts. |
| `HOMELYNK_SMS_BACKEND` | `console` | `console` prints texts to the log; `twilio` sends them |
| `HOMELYNK_TWILIO_ACCOUNT_SID`, `HOMELYNK_TWILIO_AUTH_TOKEN`, `HOMELYNK_TWILIO_FROM` | none | `FROM` is your Twilio number in `+1…` form |

**Payments**

| Variable | Default | Notes |
|---|---|---|
| `HOMELYNK_PAYMENTS_PROVIDER` | `demo` | `demo` uses the built-in test checkout; `stripe` takes real payments |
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
| `VITE_SHOW_DEMO` | shown | `false` hides the demo-account buttons. Do this in production. |

## Going live

### Database: PostgreSQL

1. Create a database and a user for HomeLink.
2. Set `HOMELYNK_DATABASE_URL`. Migrations run on startup, or set `HOMELYNK_AUTO_MIGRATE=0` and run them yourself:

```bash
cd backend && python manage.py migrate
```

3. Create your first admin. It asks for a password of 12 characters or more:

```bash
cd backend && python manage.py create-admin you@example.com "Your Name"
```

4. Add more staff from **Admin → Users & verification → Add a staff account**. Public sign-up can only create homeowner, contractor and supplier accounts.

To change the schema later: edit `models.py`, run `alembic revision --autogenerate -m "what changed"` in `backend/`, review the file it writes, and commit it. A first-release SQLite database is detected and upgraded in place.

### Hosting and cookies

Serve the frontend and the API from the **same site**: for example `https://homelynk.ca` with the API under `/api`, or `https://app.homelynk.ca` and `https://api.homelynk.ca`. The session cookie is `SameSite=Lax`, which browsers don't send on cross-site requests. If the API must live on an unrelated domain, set `HOMELYNK_COOKIE_SAMESITE=none` and `HOMELYNK_COOKIE_SECURE=1`, add the frontend's origin to `HOMELYNK_CORS_ORIGINS`, and build the frontend with `VITE_API_URL`. Some browsers block third-party cookies regardless, so same-site is strongly preferred.

Behind a proxy or load balancer, start uvicorn with `--proxy-headers --forwarded-allow-ips` set to your proxy's address, so rate limits see the real client IP.

### Email (SMTP)

1. Pick a provider and verify your sending domain there (SPF, DKIM, DMARC).
2. Set `HOMELYNK_EMAIL_BACKEND=smtp`, the `HOMELYNK_SMTP_*` values, `HOMELYNK_EMAIL_FROM` and `HOMELYNK_MAILING_ADDRESS`.
3. Every email carries a one-click unsubscribe link and `List-Unsubscribe` headers. Password resets and payment receipts are sent even to people who unsubscribed.

Emails and texts go into an outbox table first and are sent right after the request finishes. A message that fails stays there with its error: retry it from **Admin → Outbox**, or run this on a schedule as a safety net:

```bash
cd backend && python manage.py send-queued
```

### Texts (Twilio)

Set `HOMELYNK_SMS_BACKEND=twilio` and the three `HOMELYNK_TWILIO_*` values. Texts go only to people who turned them on and gave a mobile number: new leads, chosen leads and won bids. Ten-digit Canadian numbers are converted to `+1` form.

### Payments (Stripe)

1. In Stripe, create a product **Pro Bidder** with two recurring prices in CAD: $79 a month and $790 a year. Put their IDs in `HOMELYNK_STRIPE_PRICE_PRO_MONTHLY` and `HOMELYNK_STRIPE_PRICE_PRO_YEARLY`.
2. Optional: create a 13% HST tax rate and set `HOMELYNK_STRIPE_TAX_RATE_ID`. Get tax advice on what you charge.
3. Add a webhook endpoint at `https://<your site>/api/billing/stripe/webhook` for these events: `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed`, `checkout.session.expired`, `customer.subscription.updated`, `customer.subscription.deleted`. Put its signing secret in `HOMELYNK_STRIPE_WEBHOOK_SECRET`.
4. Turn on the customer portal in Stripe's billing settings (it backs the "Stripe billing portal" link on the plan page).
5. Set `HOMELYNK_PAYMENTS_PROVIDER=stripe` and `HOMELYNK_STRIPE_SECRET_KEY`.

To test locally, forward webhooks with the Stripe CLI:

```bash
stripe listen --forward-to localhost:8000/api/billing/stripe/webhook
```

How money moves: top-ups of $50, $100 or $250 become bid credit. Each bid's fee (by contract value, or the Pro Bidder rate) comes out of that credit when the bid is placed, and a bid the credit can't cover is refused with `402`. When a package is held as low-balled, its bid fees go back to the bidders as credit. Pro Bidder starts when Stripe confirms the first payment and ends at the close of the paid period after a cancel. Every change to a balance is a ledger entry, and webhook handling is idempotent, so a repeated event never grants credit twice.

### Uploads (S3)

Create a bucket, make its objects readable through a CDN or public bucket URL, and set `HOMELYNK_STORAGE_BACKEND=s3`, `HOMELYNK_S3_BUCKET`, `HOMELYNK_S3_PUBLIC_BASE_URL` (plus `HOMELYNK_S3_ENDPOINT_URL` for non-AWS stores) and the AWS credentials. Images already on local disk aren't moved; copy `backend/uploads/` into the bucket under the same prefix when you switch.

### What was and wasn't tested for this release

- **Tested:** the full backend suite on SQLite and PostgreSQL 16, and 31 browser flows through the real UI (sign-up, bidding, the 402 path, demo top-up, Pro and cancel, password reset by emailed link, notification settings, every admin screen, CSV export) against both databases.
- **Not tested against the live services:** SMTP, Twilio, Stripe and S3 ran only against stand-ins (a fake SMTP server, mocked Twilio and Stripe HTTP, `moto` for S3). The Stripe request format and webhook signature check follow Stripe's documentation. Before launch, send one real email and one real text, run a Stripe test-mode top-up and subscription with the webhook connected, and upload one image to the real bucket.

## Verify before launch

These are placeholders or need a human decision. They are marked `[verify]` in the code.

1. **Cost tables** in `backend/pricing.py`. The per-square-foot ranges, add-on amounts and trade floor rates are planning placeholders chosen so the defaults reproduce the design's figures ($57,000–$83,000 for a 900 sq ft mid-range basement, $348/month, $464/month, $34,000–$66,000 kitchen). Replace them with sourced, dated cost data.
2. **Project-management fee.** The brief said "10% of the first $20,000, 5% after [verify]". The design shows 15% and 10%, and its $7,000 example only works at those rates. The build uses 15% / 10% (`PM_FIRST_RATE`, `PM_REST_RATE`).
3. **Bid fees.** The design shows $10 / $25 / $49 / $99 by contract value and Pro Bidder at $79/month; the brief said "about $29 up to $99". The build follows the design (`PAY_PER_BID_TIERS`).
4. **Sample businesses.** Seed names come from the design (Competitive Renovations, North Shore Basements, Allandale Carpentry and others). If any are real companies, get permission before showing them with sample stats, or rename them.
5. **Legal and regulatory copy.** ESA and TSSA licensing, the 10% holdback under Ontario's Construction Act, WSIB clearance liability for sub-trades, and the CASL-style consent checkboxes should be reviewed by counsel.
6. **Bid credit and subscription terms.** Decide and publish whether unused bid credit can be refunded and whether it expires (the build never expires it), whether Pro Bidder renews automatically (it does, through Stripe, until cancelled), and how HST applies. Pro Bidder at $790 a year is "two months free" against $79 a month; confirm that price.
7. **Privacy policy.** HomeLink now stores email and text delivery records, payment records (no card numbers; Stripe holds those) and an audit log. Describe them, and how long you keep them, in a privacy policy that meets PIPEDA.

## Not built yet

- **Shared rate limits.** Limits are counted per process (see [Rate limits](#rate-limits)).
- **Refunds from the console.** Refund a payment in Stripe, then remove the credit in **Admin → Users & verification** with a reason. A Stripe refund doesn't change HomeLink's records by itself.
- **Document uploads for verification.** Contractors email their insurance and WSIB documents; an admin checks them and sets badges and expiry dates. Insurance and WSIB badges hide themselves when the date passes.
- **Two-factor sign-in** for admin accounts.
