# HomeLynk (HomeLink)

A renovation marketplace for Barrie and Simcoe County, Ontario. Homeowners get matched with verified contractors and choose up to three to talk to. General contractors post trade packages and verified sub-trades bid on them. Suppliers place products next to homeowners' budget estimates.

- **Frontend:** React 18, Vite 6, React Router 6, CSS Modules. No UI kit.
- **Backend:** FastAPI, SQLAlchemy 2 (SQLite), Pydantic 2, JWT auth.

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

Vite proxies `/api` and `/uploads` to the backend, so start both. On first start the backend creates `backend/homelynk.db` and fills it with sample data. To start over, stop the backend and delete that file.

### Demo accounts

All demo accounts use the password `homelynk-demo`. The login page has one-click buttons for the first three.

| Role | Email | What you can do |
|---|---|---|
| Homeowner | `sam@homelynk.example` | See matched contractors, choose up to three, post projects |
| Contractor | `jordan@homelynk.example` | Bid board, place bids, post trade packages, award bids, homeowner leads |
| Supplier | `alex@homelynk.example` | Showcase products in the budget planner, upload photos, see results |
| Project manager | `riley@homelynk.example` | See consultation requests |

Other seeded logins (same password): `competitive@`, `northshore@`, `keystone@`, `northline@`, `dario@` and more, all at `homelynk.example`. See `backend/seed.py`.

### Tests

```bash
cd backend
```

```bash
pip install -r requirements-dev.txt && pytest
```

44 tests cover the pricing math (the defaults reproduce the figures in the design), auth, matching and contact privacy, bids and awards, the fair-price check, products, uploads and lead forms.

## Project tree

```
backend/
  main.py              FastAPI app, CORS, static /uploads, startup seeding
  database.py          Engine, session, declarative base
  models.py            User, Project, Match, Bid, Product, Lead
  schemas.py           Pydantic request/response models and validation
  security.py          PBKDF2 password hashing, JWT, auth dependencies
  pricing.py           Cost tables and calculators (estimate, loan, PM fee, bid fee, fair-price check)
  serializers.py       ORM -> JSON, with the contact-privacy rules
  seed.py              Barrie / Simcoe County sample data
  routers/             auth, projects (+ matching), bids, products, tools, leads, uploads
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
    pages/             Home, Budget, Financing, ProjectManagers, SubTradeBids, Suppliers, Login, NotFound
    pages/app/         HomeownerDashboard, ContractorDashboard, SupplierDashboard, PmDashboard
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
| `/login` | Log in, create an account, demo accounts |
| `/app/homeowner` | My projects, choose contractors, post a project |
| `/app/contractor` | Find work (bid board), post a package, my packages, my bids, homeowner leads, plan and profile |
| `/app/supplier` | Showcase (add, pause, remove products with live preview), results, account |
| `/app/pm` | Consultation requests |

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

All JSON. Authenticated endpoints take `Authorization: Bearer <token>` from `/api/auth/login` or `/api/auth/signup`. Interactive docs: `/docs`.

| Method | Path | Who | Purpose |
|---|---|---|---|
| POST | `/api/auth/signup` | anyone | Create an account (`role`: homeowner, contractor, supplier, pm) |
| POST | `/api/auth/login` | anyone | Get a token |
| GET / PATCH | `/api/auth/me` | signed in | Read or update your profile (plan and service profile: contractors only) |
| GET | `/api/projects?scope=mine\|board\|leads` | signed in | Your projects; the bid board; homeowner leads matched to you |
| POST | `/api/projects` | homeowner or contractor | Post a project (`kind: homeowner`) or trade package (`kind: trade_package`, runs the fair-price check) |
| GET / PATCH / DELETE | `/api/projects/{id}` | owner (GET: also permitted contractors) | Read, edit, close/re-open, delete |
| GET / POST | `/api/projects/{id}/match` | homeowner owner | Interested and chosen contractors; invite more |
| POST | `/api/projects/{id}/match/interest` | invited contractor | Show interest (free) |
| POST / DELETE | `/api/projects/{id}/match/{contractor_id}/choose` | homeowner owner | Choose (max 3) or un-choose a contractor |
| POST | `/api/projects/{id}/flag` | contractor | Flag a package; three flags hold it and credit bid fees |
| GET | `/api/bids` / `/api/bids?project_id=` | contractor | Your bids / bids on your package |
| POST | `/api/bids` | contractor | Bid on a package (fee charged by tier or plan) |
| POST | `/api/bids/{id}/award` | package owner | Award; other bids are declined |
| DELETE | `/api/bids/{id}` | bidder | Withdraw an open bid |
| GET | `/api/bids/fee?value=&plan=`, `/api/bids/pricing` | anyone | Bid fee quote; pricing table |
| GET | `/api/products?project_type=&scope=public\|mine` | anyone / supplier | Sponsored products for the planner; your products with stats |
| POST / PATCH / DELETE | `/api/products[/{id}]` | supplier | Add, edit, pause/show, remove |
| POST | `/api/products/{id}/click` | anyone | Count a "View offer" click |
| GET | `/api/estimate/options` | anyone | Planner inputs, defaults, rate table |
| POST | `/api/estimate` | anyone | `{project_type, sqft, finish, region}` (plus optional `extras`, `contingency_pct`, `include_hst`, `budget`, `rate`, `years`) returns `{low, high, monthly, ...}` |
| POST | `/api/financing/calc` | anyone | `{amount, rate, years}` returns monthly payment, total interest, total cost |
| POST | `/api/pm/fee` | anyone | Project-management fee for a construction cost |
| POST | `/api/leads` | anyone | Form submissions (consent required; includes a bot honeypot) |
| GET | `/api/leads` | pm | Consultation requests |
| POST | `/api/uploads` | signed in | Image upload (PNG, JPG, WebP, GIF; 5 MB max; checked by file signature) |

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `HOMELYNK_SECRET_KEY` | development key (logged warning) | **Set this before deploying.** Signs login tokens. |
| `HOMELYNK_DATABASE_URL` | `sqlite:///backend/homelynk.db` | Any SQLAlchemy URL |
| `HOMELYNK_CORS_ORIGINS` | `http://localhost:5173,…:4173` | Comma-separated |
| `HOMELYNK_SEED` | `1` | `0` skips sample data on an empty database |
| `HOMELYNK_TOKEN_TTL_HOURS` | `168` | Login lifetime |
| `HOMELYNK_PBKDF2_ITERATIONS` | `600000` | Password hashing cost |
| `HOMELYNK_UPLOAD_DIR` | `backend/uploads` | Where uploaded images are stored |
| `VITE_API_URL` | same origin | Frontend build: API base URL when the API is on another host |
| `VITE_API_PROXY` | `http://127.0.0.1:8000` | Frontend dev server proxy target |
| `VITE_SHOW_DEMO` | shown | `false` hides the demo-account buttons |

## Verify before launch

These are placeholders or need a human decision. They are marked `[verify]` in the code.

1. **Cost tables** in `backend/pricing.py`. The per-square-foot ranges, add-on amounts and trade floor rates are planning placeholders chosen so the defaults reproduce the design's figures ($57,000–$83,000 for a 900 sq ft mid-range basement, $348/month, $464/month, $34,000–$66,000 kitchen). Replace them with sourced, dated cost data.
2. **Project-management fee.** The brief said "10% of the first $20,000, 5% after [verify]". The design shows 15% and 10%, and its $7,000 example only works at those rates. The build uses 15% / 10% (`PM_FIRST_RATE`, `PM_REST_RATE`).
3. **Bid fees.** The design shows $10 / $25 / $49 / $99 by contract value and Pro Bidder at $79/month; the brief said "about $29 up to $99". The build follows the design (`PAY_PER_BID_TIERS`).
4. **Sample businesses.** Seed names come from the design (Competitive Renovations, North Shore Basements, Allandale Carpentry and others). If any are real companies, get permission before showing them with sample stats, or rename them.
5. **Legal and regulatory copy.** ESA and TSSA licensing, the 10% holdback under Ontario's Construction Act, WSIB clearance liability for sub-trades, and the CASL-style consent checkboxes should be reviewed by counsel.

## Not built yet

- No email or SMS is sent; matches and leads only appear in the dashboards and database.
- No payments: bid fees and Pro Bidder are recorded, not charged.
- No admin console: verification badges, lead review and held packages are managed in the database.
- No rate limiting on login or forms. Add it before going public.
- Tokens are kept in `localStorage`. For production consider httpOnly cookies, Postgres instead of SQLite, and object storage for uploads.
