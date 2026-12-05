DRAFT - not legal advice. For review by an Ontario lawyer (and an accountant for tax points) before publishing.

# HomeLynk launch decisions

Prepared 2026-12-03 for the owner, your Ontario lawyer and your accountant. This memo covers launch step 4: deciding the README's "Verify before launch" items. It drafts and recommends. Every decision is yours.

**Read with:** `docs/legal/privacy-policy.md` (item 7) and `docs/legal/bid-credit-terms.md` (item 6).

**Labels used:**
- **Confirmed facts (sourced)** are checked against the code (file paths given) or a primary source (linked).
- **Interpretation** is our reading of those facts.
- **Recommendation** is what we suggest you do.
- **LEGAL VERIFICATION REQUIRED** marks law we couldn't settle. **TAX VERIFICATION REQUIRED** marks tax points for your accountant.

**Placeholders**, spelled the same in all three documents: [LEGAL ENTITY NAME], [MAILING ADDRESS], [PRIVACY OFFICER NAME AND TITLE], [PRIVACY CONTACT EMAIL], [EFFECTIVE DATE], [PROVINCE OF INCORPORATION]. The privacy policy and terms also use:
- [OWNER TO CONFIRM] slots for services and settings you haven't chosen yet (Stripe, the SMTP email provider, Twilio, S3-compatible storage and its region, your business inbox, the backup period), and [FINANCING PARTNER NAME];
- [PROPOSED: ...] for suggested periods you need to confirm.

## Launch checklist

| # | Step | Owner | Status | What's ready, what's left |
|---|---|---|---|---|
| 0 | GitHub Pages: publish only the redirect to the live site. You chose to keep the github.io address working, so instead of turning Pages off, its `index.html` and `404.html` will send visitors to the Render site, path included, once Render has given the site its address. Today they hold a static copy of the pages without the server, which is why the budget planner there says it can't reach the server. Since 2026-12-02 02:53 UTC Pages (Deploy from a branch, source /) has also published every other file as-is, because the uploaded `.nojekyll` file turns Jekyll off. The repository has been public since 2026-12-02, so this exposes nothing new, and a pattern scan of every file and commit (Stripe, AWS, GitHub, Slack, Twilio and SendGrid keys, private keys) found no secrets beyond the published demo password. To publish only the two redirect pages, delete `.nojekyll`: the root `_config.yml` then limits the build to them (checked with Jekyll 3.10.0, the version GitHub Pages uses). That also stops github.io serving the other uploaded pages, such as `data-fabric.html` and `web-design.html`. | Repository owner | Open | Record the assessment in your breach record (item 7). |
| 1 | Set HOMELYNK_SECRET_KEY and point HOMELYNK_DATABASE_URL at Postgres. | Owner (Render dashboard) | Open | `python manage.py generate-secret` prints a key. With Postgres and no key, the app now refuses to start (`backend/settings.py`, `startup_errors`). Leave `HOMELYNK_SEED` off. It's off by default for Postgres, and the app warns if it's on, because sample accounts use a published password. Hosting: Render, Ohio (US East). The web service and the PostgreSQL 16 database both run there. These code changes were merged to main on 2026-12-03. |
| 2 | Create the first admin. | Owner | Open. The tool is ready. | `python manage.py invite-admin you@example.com "Your Name"` emails a set-password link that works once, within 72 hours. Or set `HOMELYNK_BOOTSTRAP_ADMIN_EMAIL` (and `HOMELYNK_BOOTSTRAP_ADMIN_NAME`) before the first start (`backend/ops/admin_setup.py`). Email has to work first (step 3), or add `--print-link`. `create-admin` also still exists and asks for a password in the terminal (`backend/manage.py`). While email is `console`, the startup bootstrap creates the account without a link, and the copy of any email in Render's log has its link token hidden: run `invite-admin` with `--print-link` in the Shell. |
| 3 | Connect Stripe, email, Twilio and S3, and run the four live checks. | Owner | Open. No providers chosen yet. | Run `python manage.py stripe-setup --public-url <site address>`. Add `--tax-rate` only once you're registered for GST/HST (item 6). Then run `python manage.py check all --email-to <you> --sms-to <your mobile>`, or use Admin, Launch checks (`backend/ops/checks.py`). Before sending any email, set `HOMELYNK_MAILING_ADDRESS` (CASL, item 5) and `HOMELYNK_EMAIL_BACKEND=smtp`: the console backend only writes emails to the server log, so nobody receives them (on Render, with link tokens hidden). For S3, choose Canada (Central), `ca-central-1`, so uploads stay in Canada (item 7). |
| 4 | These decisions. | Owner, with your lawyer and accountant | Drafted 2026-12-03. Waiting for your decisions. | 20 decisions, listed next. Before publishing the two drafts, make code changes C1 to C21 (end of this memo) or change the drafts to match the code. |

## Your decisions at a glance

1. **Cost tables (item 1).** RECOMMENDATION: switch to dated public-source ranges now, fix windows, bathrooms and furnace/A/C first, then calibrate with local quotes within 90 days.
2. **Project-management fee (item 2).** RECOMMENDATION: keep 15% of the first $20,000 and 10% after, as designed and already shown on the site. Show HST only once registered.
3. **Bid fees and Pro Bidder prices (item 3).** DECIDED in Aric's spec and built: $10 / $25 / $49 / $95, and Pro Bidder at $79 a month or $790 a year with no fee up to $25,000, then $25 and $48. The "under $25,000" copy now says "up to".
4. **Sample businesses (item 4).** RECOMMENDATION: give the three home-page names clearly made-up replacements, label the card "Example", and rename Keystone Builds and Barrie Kitchen & Cabinet in the seed data.
5. **Contractor verification (item 5).** RECOMMENDATION: before launch, delete or rewrite every "checked" claim the code doesn't enforce, starting with the false WSIB sentence. Then enforce checks in code (C9).
6. **Regulatory wording (item 5).** RECOMMENDATION: adopt the rewrites in item 5's table, after your lawyer reviews them.
7. **CASL consent boxes and email identification (item 5).** RECOMMENDATION: add HomeLynk's mailing address and contact details under every consent box and in every email footer, and record consent wording, before launch.
8. **Financing referrals (item 5).** RECOMMENDATION: send no referrals until a partner is signed, named on the form and covered by the consent wording.
9. **Unused bid credit (item 6).** RECOMMENDATION: refund a top-up within 30 days if no bid has been placed since. Refund all unused paid credit when an account closes or HomeLynk shuts down.
10. **Credit expiry (item 6).** RECOMMENDATION: credit never expires. That's how the code works today.
11. **Fees on pulled packages (item 6).** RECOMMENDATION: credit back the fee whenever a package is closed, deleted or held before award (C10), not only after three flags.
12. **Pro Bidder renewal (item 6).** RECOMMENDATION: keep automatic renewal. Say so at checkout (C12), and give 30 days' notice of price changes.
13. **HST (item 6).** RECOMMENDATION: decide with your accountant whether to register before launch, and whether HST belongs on top-ups or on bid fees. Charge no HST until registered.
14. **Chargebacks (item 6).** RECOMMENDATION: absorb Stripe's CA$15 dispute fee and hold back only unspent disputed credit.
15. **Privacy officer (item 7).** RECOMMENDATION: name yourself for now, with a dedicated privacy inbox.
16. **Retention periods (item 7).** RECOMMENDATION: approve the proposed schedule in the privacy policy, section 9. Delete by hand on a calendar until C7 is built.
17. **Where data lives (item 7).** RECOMMENDATION: accept Render's Ohio hosting and say plainly that data is stored in the US, put S3 in Montreal, and sign each provider's data processing terms.
18. **Google Fonts (item 7).** RECOMMENDATION: self-host the fonts (C15), so visitors' browsers make no third-party request.
19. **Admin security (item 7).** RECOMMENDATION: keep admin accounts to one or two people, and build two-factor sign-in within 90 days (C19).
20. **GitHub Pages exposure (item 7).** RECOMMENDATION: keep the github.io address as a redirect to the live site and publish nothing else (step 0: delete `.nojekyll`), check that no personal information was in the published files, and write it up in your breach record either way.

---

## Item 1. Cost tables

### Current state

`backend/pricing.py` holds placeholder rates, marked `[verify]`. They were chosen so the defaults reproduce the design's figures. The budget page calls them "HomeLynk planning figures for installed work (labour and materials) in Barrie and Simcoe County, before contingency and HST" (`frontend/src/pages/Budget.jsx:453`). Estimates add `DEFAULT_CONTINGENCY_PCT = 15` and `HST_RATE = 0.13` on top (`pricing.estimate`). That's how a 900 sq ft mid-range basement comes to $57,000 to $83,000.

Aric's spec raised the default cushion from 10% to 15%. To keep the design's figures ($57,000 to $83,000 for the basement, $34,000 to $66,000 for a 150 sq ft kitchen, $348 a month), every per-unit rate below was multiplied by 1.10 / 1.15 (about 4.3% lower) and rounded to the dollar. Add-on amounts did not change. Confirm with Aric that the design figures, not the old rates, are what he wants kept.

| Type (unit) | Basic | Mid | High | Default size | Add-ons |
|---|---|---|---|---|---|
| Kitchen (per sq ft) | $115–$172 | $172–$340 | $340–$574 | 150 | island $4,000–$9,000; move plumbing $5,000–$15,000 |
| Bathroom (per sq ft) | $239–$383 | $383–$622 | $622–$957 | 50 | move drains $2,500–$6,000; heated floor $1,200–$2,800 |
| Basement (per sq ft) | $33–$49 | $49–$71 | $71–$115 | 900 | full bathroom $15,000–$25,000; legal rental suite $20,000–$40,000 |
| Roofing (per sq ft of roof) | $5–$7 | $7–$10 | $12–$19 (metal) | 1,800 | second layer $1,500–$3,500; skylight $1,500–$3,500 |
| Deck (per sq ft) | $38–$57 | $57–$86 | $86–$134 | 300 | glass railing $3,000–$7,000; stairs $1,500–$3,500 |
| Windows and doors (per opening) | $765–$1,148 | $1,148–$1,817 | $1,817–$3,061 | 10 | patio door $3,000–$6,500; entry door $2,500–$6,000 |
| Furnace and A/C (per sq ft of home) | $3–$5 | $5–$8 | $8–$12 | 2,000 | heat pump $4,000–$9,000; ductwork $1,500–$5,000 |
| Addition (per sq ft) | $239–$335 | $335–$478 | $478–$717 | 400 | bathroom $20,000–$35,000; kitchen $30,000–$60,000 |

Also placeholders:
- `REGIONS`: Barrie and Simcoe County both use a 1.0 multiplier.
- `TRADE_FLOOR_PER_SQFT`, the lowest believable price per sq ft by trade. It drives the fair-price hold on trade packages (tolerance 0.8, range ratio 3.0).

### Confirmed facts (sourced)

All amounts are before the 15% contingency and HST, the same basis as `pricing.py`. Most sources don't say whether they include HST. "Mid, default job" is the `pricing.py` mid rate times the default size.

| Type | pricing.py (mid, default job) | Public source and date | What the source says | Fit |
|---|---|---|---|---|
| Kitchen | $172–$340/sq ft. 150 sq ft: $25,800–$51,000 | [HomeStars kitchen cost guide](https://www.homestars.com/kitchen/price-guides/kitchen-cost) (page undated) | Mid-range $20,000–$39,000. Reported costs $16,402–$45,618. | Top of the range is above this guide |
| | | [HomeStars home renovation cost, 2026](https://www.homestars.com/home-constructions-renovations/price-guides/home-renovation-cost) | Mid-range kitchen $30,000–$60,000 | Overlaps; our low end is below it |
| Bathroom | $383–$622/sq ft. 50 sq ft: $19,150–$31,100 | [HomeStars Barrie bathroom costs](https://www.homestars.com/bathroom-sanitary/price-guides/bathroom-renovation-cost-barrie) (date not shown, 37 reviews) | Complete bathrooms $1,000–$50,000 | Too wide to test |
| | | HomeStars national figure (search result only; page not confirmed) | Average $7,785–$19,338 | Placeholder looks high |
| Basement | $49–$71/sq ft. 900 sq ft: $44,100–$63,900 | [HomeStars basement renovation cost](https://www.homestars.com/home-constructions-renovations/price-guides/basement-renovation-cost) (page undated) | Average $50–$100/sq ft, or $35,000–$100,000 for 700–1,000 sq ft | Low end of the range |
| Roofing | $7–$10/sq ft (high tier, metal: $12–$19) | [HomeStars roof replacement](https://www.homestars.com/roofing/price-guides/roof-replacement) (page undated) | Asphalt $4–$7, metal shingles $10–$20, steel $7–$15 per sq ft | Consistent |
| Deck | $57–$86/sq ft (basic $38–$57, high $86–$134) | [HomeStars deck costs](https://www.homestars.com/gardening-outdoors/price-guides/deck-construction-costs) (page undated) | Pressure-treated $35–$60, composite $65–$95, PVC $80–$130 per sq ft | Consistent |
| Windows and doors | $1,148–$1,817 per opening (basic $765–$1,148, high $1,817–$3,061) | [HomeStars window installation](https://www.homestars.com/windows-doors/price-guides/cost-window-installation) (page undated) | Typically $450–$900 per window installed | High in every tier |
| | | [Magic Window, 2026 guide](https://www.magicwindow.ca/blog/window-replacement-cost-in-canada-2025) (a window seller) | Vinyl $450–$950, fibreglass $800–$1,500 per window installed | High |
| Furnace and A/C | $5–$8 per sq ft of home. 2,000 sq ft: $10,000–$16,000 (basic $6,000–$10,000, high $16,000–$24,000) | [Builders Ontario, Ottawa furnace prices](https://buildersontario.com/furnace-replacement-cost-ottawa/) (checked Nov 2026) | Furnace alone $4,500–$6,500 installed | n/a, as the placeholder covers furnace plus A/C |
| | | [Get a Better Quote, Ontario HVAC guide](https://getabetterquote.pages.dev/guides/hvac-replacement-cost-ontario/) (2026, lead-generation site, single source) | Furnace plus central A/C $8,500–$18,000. Cold-climate heat pump $14,000–$25,000. | Basic tier low. Mid and high plausible. |
| Addition | $335–$478/sq ft. 400 sq ft: $134,000–$191,200 | [HomeStars home extension cost](https://www.homestars.com/home-constructions-renovations/price-guides/home-extension-cost) (page undated) | Toronto storey addition about $360–$432/sq ft | At Toronto level |
| | | [Caliber Contracting, Kitchener-Waterloo](https://calibercontracting.ca/home-addition-cost-guide-kitchener-waterloo) (2026, a contractor) | $200–$400+/sq ft | Mid-to-high |

Cost trend: Statistics Canada reports that residential building construction costs rose 0.8% in the third quarter of 2026. The 15-city composite was 111.4 (2023 = 100), up 2.7% on a year earlier ([The Daily, Q3 2026](https://www150.statcan.gc.ca/n1/daily-quotidien/261029/dq261029e-eng.pdf); [table 18-10-0289-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810028901)). We didn't confirm whether Barrie is one of the 15 cities.

No public source was checked for `TRADE_FLOOR_PER_SQFT` or the add-on amounts.

### Interpretation

- Roofing and decks match the public sources.
- Basements sit at the low end of HomeStars' Canada-wide average, which is plausible for Barrie but unproven.
- Kitchens fit the 2026 HomeStars range.
- Bathrooms look high. A per-sq-ft rate also overstates small rooms, because fixtures cost the same whatever the floor area.
- Windows are high in every tier, by roughly $300 to $1,700 per opening.
- Furnace and A/C is priced per square foot of home, but HVAC is priced by the equipment installed. The basic tier is below the furnace-plus-A/C figures we found.
- Additions are at Toronto prices. We found no Barrie source.
- None of the sources is Barrie-specific, so the "in Barrie and Simcoe County" claim on the budget page isn't supported yet. A price claim with no basis risks being a misleading representation under the Competition Act ([section 74.01](https://laws-lois.justice.gc.ca/eng/acts/C-34/section-74.01.html)). LEGAL VERIFICATION REQUIRED.

### Options

| Option | Trade-off |
|---|---|
| A. Keep the placeholders. Change the copy to "rough planning ranges for Ontario". | No work. Estimates stay unsourced, and windows and bathrooms look expensive. |
| B. Replace with the public-source ranges above, dated, with sources named on the budget page. | About a day of work for the developer, plus updating the pricing tests, which assert the design's figures. Still not local. |
| C. Calibrate with recent job costs from 5 to 10 Barrie contractors. | Most accurate. Takes 2 to 3 weeks and depends on contractors' goodwill. |
| D. B now, then C within 90 days, then a quarterly check against Statistics Canada's index. | Best balance. Needs one owner. |

### Recommendation

Option D.
- Before launch, bring windows to the sourced range: vinyl $450–$950 and fibreglass $800–$1,500 per window.
- Price furnace and A/C per system, not per square foot: a furnace $4,500–$6,500; furnace plus A/C $8,500–$18,000; cold-climate heat pump $14,000–$25,000, single source.
- Lower or re-source bathrooms.
- Change `Budget.jsx` to say "Ontario planning ranges from [sources], updated [date]" until local data exists.
- Record the source and date beside each rate in `pricing.py`.

This memo doesn't change `pricing.py`.

### Owner decision needed

- [ ] Choose option A, B, C or D, approve the new window, bathroom and furnace/A/C ranges, and name who collects local quotes.

### Where it lives

- `backend/pricing.py`: `PROJECT_TYPES`, `REGIONS`, `TRADE_FLOOR_PER_SQFT`, `DEFAULT_CONTINGENCY_PCT`, `HST_RATE`.
- `frontend/src/pages/Budget.jsx` (lines 389–394).
- The pricing tests in `backend/tests`.

---

## Item 2. Project-management fee

### Current state

`backend/pricing.py` charges 15% of the first $20,000 and 10% of the rest (`PM_FIRST_BRACKET = 20_000`, `PM_FIRST_RATE = 0.15`, `PM_REST_RATE = 0.10`). The minimum project is $5,000 (`PM_MIN_PROJECT`). The site shows this:
- `frontend/src/pages/ProjectManagers.jsx`, lines 148, 169–173, 211–213 and the footnote at 232: "Plus HST. Drawings, engineering and permit fees are extra, at cost."
- The estimate card (`frontend/src/components/EstimateCard.jsx`).

The brief had suggested 10% and 5%.

### Confirmed facts (sourced)

- On a $60,000 project, 15% / 10% gives $3,000 + $4,000 = $7,000, an effective rate of 11.7%. That's the design's example (`pricing.py` docstring). 10% / 5% would give $2,000 + $2,000 = $4,000, or 6.7%.
- HomeLynk doesn't take or hold project payments. There's no payment code for project management. The service is booked through the `pm_consultation` form (`backend/routers/leads.py`).
- We didn't verify any public benchmark for Ontario renovation project-management fees in this session.
- A business can charge HST only once it's registered (see item 6). TAX VERIFICATION REQUIRED.

### Interpretation

15% / 10% matches every number already on the site. Changing it means changing copy and tests. "Drawings, engineering and permit fees are extra, at cost" is probably not drip pricing, because those costs vary and aren't charged by HomeLynk. LEGAL VERIFICATION REQUIRED.

### Options

| Option | Trade-off |
|---|---|
| A. Keep 15% / 10% | No change. Above the brief's figure. |
| B. 10% / 5% | Cheaper for homeowners, but halves the margin. Needs copy and test changes. |
| C. A flat percentage with a minimum fee | Simple to explain. Needs code and copy changes. |

### Recommendation

Option A for launch. Review it after the first five project-management clients. Show "Plus HST" only once registered. Use a written project-management agreement for each client (lawyer question 9).

### Owner decision needed

- [ ] Confirm 15% / 10% (or choose B or C), and confirm the $5,000 minimum.

### Where it lives

`backend/pricing.py` (lines 258–264, `pm_fee`), `frontend/src/pages/ProjectManagers.jsx`, `frontend/src/components/EstimateCard.jsx`.

---

## Item 3. Bid fees

### Current state

- **Pay per bid** (`backend/pricing.py`, `PAY_PER_BID_TIERS`, which `bid_fee` now reads, so the charged fee can't drift from the published table): under $5,000, $10; $5,000 to $25,000, $25; over $25,000 up to $100,000, $49; over $100,000, $95 (Aric's spec; the design screenshots showed $99). The value used is the midpoint of the posted range (`contract_value`).
- **Pro Bidder**: $79 a month or $790 a year (`PRO_MONTHLY`, `PRO_YEARLY`). On Pro, bids are free up to and including $25,000 (`PRO_FREE_UP_TO`), then $25 (`PRO_MID_FEE`) and $48 (`PRO_TOP_FEE`).
- **Credit packs**: $50, $100 and $250 (`backend/billing.py`, `CREDIT_PACKS`).

### Confirmed facts (sourced)

- $790 is exactly 10 × $79, so "two months free" is accurate (`frontend/src/pages/app/Billing.jsx:111` and `:213`).
- "Half price on bigger jobs" (`SubTradeBids.jsx`): $25 is half of $49 and $48 is half of $95, each rounded up to the dollar ($24.50 and $47.50).
- The code gives Pro a $0 fee at exactly $25,000. The page said "every package under $25,000"; it now says "up to", matching the code and Aric's spec.
- We verified no market benchmark for bid fees in this session.

### Interpretation

The tiers are coherent and small next to job values. Change the two copy points so the advertised price matches the charged price.

### Options

| Option | Trade-off |
|---|---|
| A. Keep the design tiers | As built and tested. |
| B. The brief's "about $29 up to $99", with fewer tiers | Simpler. A higher entry fee may deter small subs. Needs code, copy and test changes. |
| C. Option A, plus a welcome credit given by hand | No code: admins can already add credit with a note (`backend/routers/admin.py`, credit adjust). Label it promotional, so it isn't refundable (terms, section 5.5). |

### Recommendation

Option A, optionally with C. Fix "under $25,000" to "up to $25,000" and "Half price" to "About half price" (C17).

### Owner decision needed

- [x] Tiers $10 / $25 / $49 / $95 and Pro Bidder at $79 and $790 with $25 and $48 above $25,000 (Aric's spec).
- [ ] Confirm the credit packs, and whether to give a welcome credit.

### Where it lives

`backend/pricing.py` (lines 266–279, 333–350), `backend/billing.py`, `frontend/src/pages/SubTradeBids.jsx`, `frontend/src/pages/app/Billing.jsx`.

---

## Item 4. Sample businesses

### Current state

- `backend/seed.py` creates 18 sample businesses, plus two staff accounts, HomeLynk's Riley Chen (pm) and Morgan Lee (admin). All are marked `is_sample=True`, use 555-01xx phone numbers and use `@homelynk.example` email addresses.
- Seeding runs only on an empty SQLite database by default (`backend/settings.py`, `HOMELYNK_SEED`), so production Postgres doesn't get these businesses.
- But the public home page hard-codes three of them in a "Sample project" card, each tagged "Verified" and "Insured" with years in business and case-study counts (`frontend/src/pages/Home.jsx:18–22`). These appear on the live site.

### Confirmed facts (sourced)

Each name was searched on 2026-12-03 with a general web search, with Barrie, Simcoe or Ontario added. That isn't a search of the Ontario Business Registry.

| Business (seed role) | Result | Closest real businesses found |
|---|---|---|
| Competitive Renovations (GC; on the home page) | No match | "Barrie Renovations", 4 Alliance Blvd, Barrie ([RenoQuotes](https://renoquotes.com/en/contractor/barrie_renovations)), a different name |
| North Shore Basements (GC; on the home page) | No match | none |
| Allandale Carpentry (GC; on the home page) | No match | Allandale is a Barrie neighbourhood. Barrie carpenters such as AKI Custom Carpentry are listed on [HomeStars](https://www.homestars.com/carpentry/carpenter-pros/barrie). |
| Tollendal Build Co. (GC) | No match | Tollendal is a south Barrie area. Tollendale Village is an unrelated seniors' residence ([infoBarrie](https://infobarrie.cioc.ca/record/BAR0514)). |
| Painswick Home Services (GC) | No match | Painswick is a Barrie neighbourhood. Simcoe Huronia Home Services is an unrelated community agency ([infoBarrie](https://infobarrie.cioc.ca/record/BAR1273)). |
| Reid Renovations (GC) | No match | none |
| Keystone Builds (GC) | **No exact match, but several similar names** | Keystone Developments 2021, Vaughan ([Houzz](https://www.houzz.com/professionals/home-builders/keystone-developments-2021-pfvwus-pf~315025142)); Keystone Ridge Developments, Toronto ([Alignable](https://www.alignable.com/toronto-on/keystone-ridge-developments-ltd)); Keystone Project Partners, GTA ([Bark](https://www.bark.com/en/ca/b/keystone-project-partners-formerly-margoon-homes/AQzo8/)); Keystone Heritage ([HomeStars](https://www.homestars.com/send-request-to/keystone-heritage)) |
| Lakeshore Custom Homes (GC) | No match | none |
| Simcoe Reno Group (GC) | No match | Toronto Reno Group, Toronto ([Yellow Pages](https://www.yellowpages.ca/bus/Ontario/Toronto-Reno-Group/100961990.html)) |
| Dario Tile & Stone (sub-trade) | No match | none |
| Bayview Flooring (sub-trade) | No match | none |
| Northline Electric (sub-trade) | No match | Northline Utilities LLC, likely US ([chamber listing](https://members.capitalregionchamber.com/activememberdirectory/Details/northline-utilities-842614)) |
| Brightwire Electrical (sub-trade) | No match | none |
| Signal Electric (sub-trade) | No match | Simcoe Electric Inc., Barrie, a different name ([RenoQuotes Barrie electricians](https://renoquotes.com/en/directory/ON/barrie/electrician)) |
| Clearline Drywall (sub-trade) | No match | none |
| True Level Drywall (sub-trade) | No match | none |
| Flowpoint Plumbing (sub-trade) | No match | none |
| Barrie Kitchen & Cabinet (supplier) | **No exact match, but similar Barrie names** | "Barrie Kitchen Saver" appeared in Barrie directory results (link not captured). Barlow Cabinet Works, Barrie ([Yellow Pages](https://www.yellowpages.ca/bus/Ontario/Barrie/Barlow-Cabinet-Works/156937.html)). |

We didn't search the staff names, the people's names in `seed.py`, or "HomeLynk" itself.

### Interpretation

- No sample name matched a real Barrie, Simcoe or Ontario business.
- A web search can't rule out a registered name with no website.
- "Keystone Builds" sits among several real Ontario "Keystone" builders. "Barrie Kitchen & Cabinet" is a plain place-and-product name that a real Barrie shop could easily use.
- The real risk is the home page: plausible local names shown as "Verified" and "Insured" could be read as real endorsements. LEGAL VERIFICATION REQUIRED on Competition Act exposure.

### Options

| Option | Trade-off |
|---|---|
| A. Keep every name | No work. Risk of confusion with a real business, now or later. |
| B. Rename Keystone Builds and Barrie Kitchen & Cabinet only | Small change. Leaves the home page as it is. |
| C. Option B, plus clearly made-up names on the home page and a card label "Example only, not real businesses" | Small change. Removes most of the risk. |
| D. Also run an Ontario Business Registry search on all names | Most certain. Costs a registry search fee. |

### Recommendation

Option C. Option D is optional before any marketing push.

### Owner decision needed

- [ ] Choose A, B, C or D, and approve the replacement names.

### Where it lives

`frontend/src/pages/Home.jsx:18–22` (live site), `backend/seed.py` (development and demo data only), and any tests that use the names.

---

## Item 5. Legal and regulatory copy

### Current state

The site makes claims about ESA and TSSA licensing, the Construction Act holdback, WSIB clearances, contractor checks and consent.

The code doesn't enforce any check before a contractor is matched or bids:
- `place_bid` checks the role, that the package is open and passed the price check, and the fee (`backend/routers/bids.py`).
- `invite_contractors` sorts by number of badges but doesn't exclude unverified contractors (`backend/routers/projects.py`).
- Badges and expiry dates are set by hand by an admin (`backend/routers/admin.py`). Expired insurance and WSIB badges hide themselves (`backend/models.py`, `active_badges`).

### Confirmed facts (sourced)

| # | Claim (quoted) | File | Primary source | Accurate? |
|---|---|---|---|---|
| 1 | "Verified Licence. Trade licences checked where the work needs one, like ESA for electrical and TSSA for gas." | `frontend/src/pages/Home.jsx:148–149` | Electrical contracting for hire needs an ECRA/ESA licence ([ESA licensing](https://esasafe.com/licensing); [O. Reg. 570/05](https://www.ontario.ca/laws/regulation/050570)). Gas work needs a certificate ([O. Reg. 215/01](https://www.ontario.ca/laws/regulation/010215)). Contractors register under [O. Reg. 212/01](https://www.ontario.ca/laws/regulation/010212) (exact wording not confirmed). | The law is right. The "checked" practice isn't enforced in code. |
| 2 | "Licences where the trade needs them. Electrical, gas and other regulated trades checked against the right registry." | `frontend/src/pages/SubTradeBids.jsx:82–83` | As row 1. Plumbing and electrical work are compulsory trades: workers need a Certificate of Qualification or must be registered apprentices ([Skilled Trades Ontario](https://skilledtradesontario.ca/about-trades/work-in-the-compulsory-trades); [Ontario](https://ontario.ca/page/compulsory-trades-and-enforcement)). | The law is right. Not enforced. |
| 3 | "Licensed electrical contractors"; "Licensed plumbers, rough-in to finish" | `SubTradeBids.jsx:73–74` | As row 2 | Electrical: right term. Plumbers hold a certificate, not a provincial "licence". Say "certified plumbers". |
| 4 | "100% of contractors checked for business registration and insurance" | `Home.jsx:88` | Code above. There's no business-registration field, only a hand-set badge. | **Not true today.** |
| 5 | "Every contractor on HomeLynk is checked before they can bid on your project: business registration, liability insurance, licences where the trade needs them, and real past work." | `Home.jsx:250–252` | Code above. Homeowner projects use invitations, not bids. | **Not true today.** |
| 6 | "licensed, insured local contractors"; welcome email: "up to three verified contractors" | `Home.jsx:211`, `ProjectManagers.jsx:126`, `backend/routers/auth.py:129` | Code above | **Not true today.** |
| 7 | "Reference calls, visits to past jobs where possible, and licence, insurance and WSIB status confirmed directly." | `ProjectManagers.jsx:28` | Describes a manual service | True only if staff do it for every project. |
| 8 | "We check each stage before a payment goes out, including the 10% holdback under Ontario's Construction Act, and walk the final deficiency list with you." | `ProjectManagers.jsx:48` | "Holdback" means 10% of the value of the services or materials supplied, required to be withheld under Part IV ([Construction Act, s. 1(1)](https://www.ontario.ca/laws/statute/90c30)). Release rules: section not verified. HomeLynk handles no project payments. | The 10% is right. LEGAL VERIFICATION REQUIRED on the homeowner's duties and on HomeLynk's liability for "checking". |
| 9 | "In Ontario, hiring a sub-trade without a valid WSIB clearance can leave you responsible for their unpaid premiums. HomeLynk checks clearance before a sub can bid on your job." | `SubTradeBids.jsx:308–310` | Without a valid clearance, a principal may be liable for the contractor's WSIB payment obligations, up to the labour portion of the contract. A valid clearance relieves that liability for its validity period ([WSIB clearances](https://www.wsib.ca/en/clearances)). Workplace Safety and Insurance Act, section 141 (section not verified). | First sentence: right in substance. **Second sentence: false.** `place_bid` has no WSIB check. |
| 10 | "WSIB clearance on file. Checked when they join and tracked, so you know it's current." | `SubTradeBids.jsx:79` | `models.py` tracks `wsib_expires_on` and hides expired badges | Tracking is true. "Checked when they join" is optional and done by hand. |
| 11 | "Licensed, insured, WSIB-cleared sub-trades pay per bid or join Pro Bidder" | `SubTradeBids.jsx:150` | Code above. Sole proprietors and independent operators doing only home renovation directly for homeowners are exempt from mandatory coverage ([WSIB construction FAQ](https://www.wsib.ca/en/faq-mandatory-coverage-construction)). | **Not true today.** |
| 12 | "WSIB clearance is shown too, where it applies." | `Home.jsx:355` | Homeowners hiring for residential renovation don't need a clearance ([WSIB clearances](https://www.wsib.ca/en/clearances)) | True |
| 13 | "Customer Reviewed. Reviews only from homeowners who actually hired that contractor through HomeLynk."; "reviews from other contractors"; "credentials, reviews, a short video"; "add a few photos" | `Home.jsx:153–154`, `SubTradeBids.jsx:45`, `Home.jsx:101`, `Home.jsx:97` | No reviews, video or project-photo feature exists (`backend/models.py`) | **Not true today.** |
| 14 | "Pick up to three. Only they get your name, number and address." | `Home.jsx:105` | `projects.py` shares name, phone, email and town with chosen contractors. No address is collected. | Mostly true. Say "name, phone, email and town". |
| 15 | Consent boxes: "Yes, HomeLynk can email me about the launch and early access. I can unsubscribe at any time." (and the same pattern for sub-trade bidding, supplier partnerships and project management) | `Home.jsx:381`, `SubTradeBids.jsx:334`, `Suppliers.jsx:191`, `ProjectManagers.jsx:290` | A consent request must state the purpose and who is asking ([CASL s. 10(1)](https://laws-lois.justice.gc.ca/eng/acts/E-1.6/section-10.html)). It must include the sender's name, a mailing address plus a phone number, email or web address, and a statement that consent can be withdrawn ([SOR/2012-36](https://laws-lois.justice.gc.ca/eng/regulations/SOR-2012-36/FullText.html)). The sender has to prove consent ([CRTC record-keeping advisory](https://www.canada.ca/en/radio-television-telecommunications/news/2016/07/enforcement-advisory-notice-for-businesses-and-individuals-on-how-to-keep-records-of-consent.html)). | Partly. Purpose, name and withdrawal are there. **Mailing address and contact details are missing.** Only yes/no is stored, not the wording (`backend/models.py`, Lead). The optional updates box is separate, which is good. |
| 16 | "I agree that HomeLynk may share my name, email, phone and town with a HomeLynk financing partner so they can contact me." | `Financing.jsx:225` | The form also collects amount, project and timing (`Financing.jsx:55–62`), and they're emailed to the team. The OPC's [meaningful consent guidelines](https://www.priv.gc.ca/en/privacy-topics/business-privacy/collecting-personal-information/consent/gl_omc_201805/) stress telling people which parties get their information. | **Incomplete.** No partner is named, and not every shared field is listed. |
| 17 | "Password resets and payment receipts are always emailed. Every email has a one-click unsubscribe link." | `frontend/src/pages/app/NotificationSettings.jsx:93` | Required emails carry no unsubscribe link (`backend/notifications.py`, `notify_user`), and neither do form confirmations (`backend/routers/leads.py`). CASL s. 6(6) lifts only the consent requirement for listed transactional messages ([CASL s. 6](https://laws-lois.justice.gc.ca/eng/acts/E-1.6/section-6.html)). Commentary says identification and unsubscribe still apply, but the [CRTC FAQ](https://crtc.gc.ca/eng/com500/faq500.htm) didn't confirm it. | **Second sentence not true.** LEGAL VERIFICATION REQUIRED on whether these messages need the link. |
| 18 | "We only use your details to contact you about HomeLynk." | `frontend/src/components/Footer.jsx:23` | Details go to chosen contractors (`projects.py`), winning bidders (`bids.py`), a financing partner (`leads.py`) and service providers | **Not true.** Replace with a privacy policy link. |
| 19 | Email footer: "HomeLynk · Barrie, Ontario", then the mailing address if set, then "Turn off these emails" | `backend/notifications.py:129–134` | Messages must identify the sender and include an unsubscribe mechanism ([CASL s. 6](https://laws-lois.justice.gc.ca/eng/acts/E-1.6/section-6.html)). Identification means a mailing address plus a phone number, email or web address (SOR/2012-36). | Compliant once `HOMELYNK_MAILING_ADDRESS` is set and a contact method is added. |
| 20 | Text messages: "HomeLynk: … Reply STOP to opt out." | `notifications.py:218` | Twilio honours STOP and blocks later sends ([Twilio opt-out keywords](https://support.twilio.com/hc/en-us/articles/223134027-Twilio-Support-for-Opt-Out-Keywords-SMS-STOP-Filtering)). HomeLynk doesn't record it. | The opt-out works at Twilio. Sender identification in texts: LEGAL VERIFICATION REQUIRED. |
| 21 | Unsubscribe link never expires and takes effect at once | `backend/security.py` (`create_unsubscribe_token`), `backend/routers/notifications.py` | The mechanism must stay valid for at least 60 days, and requests must be honoured within 10 business days (CASL s. 11, [ISED explanation](https://ised-isde.canada.ca/site/canada-anti-spam-legislation/en/node/7)) | Compliant |

### Interpretation

- The legal statements (ESA, TSSA, holdback, WSIB liability) are broadly right.
- The problems are HomeLynk's own promises. The site says contractors are checked before they're matched or bid, and the code doesn't enforce that.
- Row 9's second sentence is the most serious. A general contractor who relies on it and hires an uncleared sub could face the WSIB liability the same paragraph warns about.
- Unenforced claims like rows 4–6, 9, 11 and 13 risk being false or misleading representations under the Competition Act ([s. 74.01](https://laws-lois.justice.gc.ca/eng/acts/C-34/section-74.01.html)). LEGAL VERIFICATION REQUIRED.
- The CASL gaps (rows 15, 17, 19, 20) are cheap to fix.

### Options

| Option | Trade-off |
|---|---|
| A. Change the copy to match the code: "We check… when you send us documents", badges explained, no "100%" | Hours of work. Weaker marketing. |
| B. Enforce in code (C9): bidding on trade packages needs unexpired insurance and WSIB badges, electrical or gas packages also need the licence badge, and invitations only go to contractors with insurance and business badges | Makes the promises true. A few days of work. Slower onboarding, because contractors can't act until you've checked their documents. |
| C. A now, B within 30 days | Safe at launch, strong later. |

### Recommendation

Option C.

**Before launch:**
- Delete the second sentence of row 9.
- Remove the "100%" stat.
- Remove the reviews, video and photos claims, and fix rows 6 and 14.
- Add identification under every consent box: "HomeLynk ([LEGAL ENTITY NAME]), [MAILING ADDRESS], [PRIVACY CONTACT EMAIL]. You can withdraw consent at any time."
- Fix rows 17 and 18.
- Hold financing referrals.

**Suggested rewrites, for your lawyer:**
- Row 8: "We remind you to keep back the 10% holdback the Construction Act requires, and tell you when it's due to be released."
- Row 9: "In Ontario, if you hire a sub-trade without a valid WSIB clearance, you may be liable for what they owe WSIB, up to the labour portion of the contract. Check the WSIB badge before you award."
- Electrical contractor profiles: show the ECRA/ESA licence number. ESA's licensing page describes the licence number rules (LEGAL VERIFICATION REQUIRED on the advertising requirement).

### Owner decision needed

- [ ] Choose A, B or C, approve the rewrites, and decide whether badges become required for bidding and matching.

### Where it lives

- Copy: `frontend/src/pages/Home.jsx`, `SubTradeBids.jsx`, `ProjectManagers.jsx`, `Suppliers.jsx`, `Financing.jsx`, `app/NotificationSettings.jsx`, `app/ContractorDashboard.jsx`, `frontend/src/components/Footer.jsx`, `LeadForm.jsx`.
- Code: `backend/routers/bids.py`, `projects.py`, `admin.py`, `auth.py`, `leads.py`, `backend/notifications.py`.

---

## Item 6. Bid credit and subscription terms

Full draft: `docs/legal/bid-credit-terms.md`.

### Current state

- **Credit**: whole dollars, can't go below zero (`backend/models.py`). Each change writes a ledger row (`billing.apply_credit`). Credit **never expires**.
- **Fees come back as credit** only when three contractors flag a package (`projects.py`, `flag_package`). Withdrawing a bid deletes it with no refund (`bids.py`).
- **Pro Bidder renews automatically** through Stripe until cancelled. Cancelling keeps Pro to the end of the paid period (`billing.cancel_subscription`, `cancel_at_period_end`), with no partial refund.
- **HST** is added at checkout only if `HOMELYNK_STRIPE_TAX_RATE_ID` is set (`billing._tax_rates`). `stripe-setup --tax-rate` creates an exclusive 13% rate.
- **Refunds are manual**: refund the payment in Stripe, then an admin removes the credit in the admin console with a note (README, "Not built yet"). A Stripe refund or chargeback doesn't change HomeLynk's records by itself, and no payment is ever marked "refunded".

### Confirmed facts (sourced)

- **Consumer law.** A CPA 2002 "consumer" is an individual acting for personal, family or household purposes, not business purposes ([CPA 2002 s. 1](https://www.ontario.ca/laws/statute/02c30)). O. Reg. 17/05 bans expiry dates on gift cards under consumer agreements (ss. 23, 25.3; [O. Reg. 17/05](https://www.ontario.ca/laws/regulation/050017)). The CPA 2023 isn't in force ([e-Laws](https://www.ontario.ca/laws/statute/23c23)).
- **HST.** Ontario HST is 13%. The small supplier threshold is $30,000 over four consecutive calendar quarters ([CRA](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/when-register-charge)). The CRA treats selling a gift certificate as not a supply, with tax on redemption ([CRA](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/p-202/gift-certificates.html)).
- **Stripe.** Stripe charges CA$15 per dispute in Canada ([Stripe pricing](https://stripe.com/ca/pricing)). Subscriptions invoice automatically each period ([Stripe](https://docs.stripe.com/billing/subscriptions/payment)).
- **Drip pricing.** Prices advertised without fixed obligatory fees are misleading, unless the extra amounts are imposed by law ([Competition Act s. 74.01(1.1)](https://laws-lois.justice.gc.ca/eng/acts/C-34/section-74.01.html)).

### Interpretation

- Credit sold to contractors for bidding is a business purchase, so the gift card ban on expiry likely doesn't apply. LEGAL VERIFICATION REQUIRED.
- If bid credit is treated like a gift certificate, HST belongs on bid fees, not top-ups. The code does the opposite. TAX VERIFICATION REQUIRED.

### Options for unused credit

| Option | Trade-off |
|---|---|
| A. No refunds of unused credit | Simplest. Invites chargebacks and ill will. |
| B. Refund a top-up within 30 days if no bid has been placed since | Cheap, fair, easy to check from the ledger. |
| C. Refund unused credit any time on request | Most generous. More admin work and cash-flow risk. |
| D. Refund only when an account closes | Middle ground. |

### Recommendation

- Options B and D together, as drafted in the terms.
- No expiry.
- Credit back fees on every package pulled before award (C10).
- Keep automatic renewal, add the notice at checkout (C12), and give 30 days' notice of Pro Bidder price changes.
- Absorb the dispute fee.
- Charge no HST until registered, and settle with your accountant when HST applies.
- Confirm $79 and $790.

### Owner decision needed

- [ ] Approve the refund policy (A, B, C, D, or B and D), no expiry, the fee credit-back scope, the auto-renewal wording, the price-change notice period, the dispute approach and the HST approach.

### Where it lives

`backend/billing.py`, `backend/pricing.py`, `backend/routers/billing.py`, `backend/routers/projects.py`, `backend/routers/bids.py`, `backend/routers/admin.py`, `frontend/src/pages/app/Billing.jsx`, `frontend/src/pages/SubTradeBids.jsx`.

---

## Item 7. Privacy policy

Full draft: `docs/legal/privacy-policy.md`.

### Current state

HomeLynk stores:
- accounts, projects, bids and leads, with consent stored only as yes/no;
- full copies of every email and text sent, including password reset links;
- payments (no card numbers), the credit ledger and an audit log (no IP addresses).

Gaps:
- Nothing is ever deleted automatically. There are no retention fields and no deletion job (`backend/models.py`).
- Uploads keep hidden image data (EXIF) and are never deleted (`backend/routers/uploads.py`, `backend/storage.py`).
- There's no privacy page or link, and no account closure or data export. Admins can only deactivate accounts (`backend/routers/admin.py`).
- The public product listing shows the supplier's personal name (`backend/serializers.py`, `product_out`).

The only third-party request is Google Fonts (`frontend/index.html`). We found no analytics or trackers. There are two cookies, `homelynk_session` and `homelynk_csrf`, each lasting up to 7 days (`backend/settings.py`, `backend/security.py`).

Hosting is on Render in Ohio (US East), for both the web service and the PostgreSQL 16 database. Render has no Canadian region ([Render regions](https://render.com/docs/regions)). Stripe, the SMTP email provider, Twilio and S3-compatible storage haven't been chosen yet, so the privacy policy leaves each as an [OWNER TO CONFIRM] slot.

### Confirmed facts (sourced)

- **Breach reporting.** Report breaches that create a real risk of significant harm to the OPC, and notify the people affected ([PIPEDA s. 10.1](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/section-10.1.html)). Keep a record of every breach for 24 months after determining it happened ([SOR/2018-64 s. 6](https://laws-lois.justice.gc.ca/eng/regulations/SOR-2018-64/section-6.html)).
- **Access requests.** Answer within 30 days, extendable by 30 ([OPC access bulletin](https://priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/pipeda-compliance-help/pipeda-interpretation-bulletins/interpretations_05_access)).
- **Retention.** Destroy, erase or anonymize what's no longer needed ([Schedule 1, 4.5.3](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/page-7.html)). Keep tax records 6 years from the end of the tax year ([CRA](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/keeping-records/where-keep-your-records-long-request-permission-destroy-them-early.html)).
- **Cross-border.** Sending information to a provider for processing is a "use", and the organization stays accountable and must be open about it ([OPC cross-border guidelines](https://www.priv.gc.ca/en/privacy-topics/airports-and-borders/gl_dab_090127/)).
- **Backups.** Render Postgres point-in-time recovery keeps 3 days of history on Hobby and 7 days on Pro and above ([Render](https://render.com/docs/postgresql-backups)).
- **S3 in Canada.** Amazon S3 has a Montreal region, `ca-central-1` ([AWS](https://docs.aws.amazon.com/general/latest/gr/s3.html)).
- **Google Fonts** receives visitors' IP addresses but sets no cookies ([Google](https://developers.google.com/fonts/faq/privacy)).
- **Bill C-36** (Protecting Privacy and Consumer Data Act) had first reading on June 15, 2026 and isn't law ([Parliament](https://www.parl.ca/DocumentViewer/en/45-1/bill/C-36/first-reading)).

### Interpretation

- The policy can honestly describe what HomeLynk does today, but its retention and rights sections are only true if you delete and export data by hand until C7 and C8 exist.
- On the GitHub Pages exposure (step 0): the repository has been public since 2026-12-02, so its files and history are public whether or not Pages is on. The files are code and fictional sample data. If no real person's information was in them, it likely isn't a "breach of security safeguards" involving personal information. Even so, writing up the assessment costs nothing. LEGAL VERIFICATION REQUIRED.

### Options

| Option | Trade-off |
|---|---|
| A. Publish the draft as is, with the owner notes resolved by manual processes | Fast. Depends on discipline. |
| B. Make the "before launch" code changes (C1–C6, C14–C16), then publish | About a week of work. Promises match the code. |
| C. Wait until all code changes are done | Delays launch for little extra benefit. |

### Recommendation

Option B.
- Name yourself as privacy officer, with a dedicated inbox.
- Approve the retention schedule.
- Choose S3 `ca-central-1`.
- Sign the data processing terms of Render, Stripe, Twilio, your email provider and S3.
- Start a simple breach record now (date, what happened, information involved, risk assessment, who was told), beginning with the GitHub Pages exposure.
- Keep a log of privacy requests.

### Owner decision needed

- [ ] Name the privacy officer, approve the retention periods, choose the email and storage providers and regions, and approve publishing once C1–C6 and C14–C16 are done.

### Where it lives

`backend/models.py`, `backend/notifications.py`, `backend/serializers.py`, `backend/routers/*`, `backend/security.py`, `backend/ratelimit.py`, `frontend/index.html`, `frontend/src/components/Footer.jsx`.

---

## Code changes needed before these policies are true

From all three documents. "Before launch" means before the privacy policy or terms are published. Nothing here has been changed. This memo only lists the changes.

| # | Change | Files | Needed for | When |
|---|---|---|---|---|
| C1 | Add privacy policy and terms pages, link them from the footer and sign-up, and replace "We only use your details to contact you about HomeLynk." | `frontend/src/components/Footer.jsx`, `frontend/src/App.jsx`, new pages | Privacy policy, sections 1, 4; item 5 row 18 | Before launch |
| C2 | Add identification (name, mailing address, contact) and a withdrawal statement under every consent box. On the financing form, name the partner and list every field shared. | `frontend/src/components/LeadForm.jsx`, `frontend/src/pages/Home.jsx`, `SubTradeBids.jsx`, `Suppliers.jsx`, `ProjectManagers.jsx`, `Financing.jsx` | Privacy policy, sections 5, 8; item 5 rows 15–16 | Before launch |
| C3 | Record consent: the wording shown, the form and the time, for leads and sign-up. At sign-up, add terms and privacy acceptance, an optional updates box and an 18+ confirmation. | `backend/models.py` (Lead, User), `backend/schemas.py` (`LeadCreate`, `SignupIn`), `backend/routers/leads.py`, `backend/routers/auth.py`, `frontend/src/components/LeadForm.jsx`, `frontend/src/pages/Login.jsx` | Privacy policy, sections 8, 9, 13 | Before launch |
| C4 | Emails: add a contact method to the footer, and add an unsubscribe link to form confirmations and receipts. Add an unsubscribe route for leads who opted into updates. In texts, link to a page with HomeLynk's identification. | `backend/notifications.py` (`queue_email`, `notify_user`), `backend/routers/leads.py`, `backend/routers/notifications.py` | Privacy policy, section 8; item 5 rows 17, 19, 20 | Before launch |
| C5 | Sync STOP/START: set `notify_sms` off when Twilio reports an opted-out number (error 21610) or on an inbound STOP | `backend/notifications.py` (`send_one`), new inbound webhook router, `backend/main.py` | Privacy policy, section 8 | Before texts are turned on |
| C6 | Remove password reset and admin invite links from the stored copy once sent | `backend/notifications.py` (`send_one`), `backend/routers/auth.py`, `backend/ops/admin_setup.py` | Privacy policy, sections 3, 9 | Before launch |
| C7 | Retention job: delete or anonymize per the privacy policy, section 9 (messages, leads, audit log, inactive accounts, projects and bids). Keep payments and the ledger for 6 years. | new `backend/ops/retention.py`, `backend/manage.py`, `backend/models.py` | Privacy policy, section 9 | Within 90 days; by hand until then |
| C8 | Self-serve account closure and data export. Admin delete or anonymize. | `backend/routers/auth.py`, `backend/routers/admin.py`, `frontend/src/pages/app/` (settings page) | Privacy policy, section 11; terms, section 5.5 | Within 90 days; by hand until then |
| C9 | Enforce verification: unexpired insurance and WSIB badges to bid, licence badge for electrical and gas packages, and only verified contractors invited. Or change the copy. | `backend/routers/bids.py` (`place_bid`), `backend/routers/projects.py` (`invite_contractors`), `backend/routers/auth.py:129`, `frontend/src/pages/Home.jsx`, `SubTradeBids.jsx`, `ProjectManagers.jsx` | Item 5 rows 1–11 | Copy before launch; code within 30 days |
| C10 | Credit back bid fees whenever a package is closed, deleted or held before award | `backend/routers/projects.py` (`update_project`, `delete_project`, `_apply_price_check`), `backend/routers/admin.py` (`close_package`) | Terms, section 5.1 | Before launch, or narrow section 5.1 |
| C11 | Handle Stripe refunds and disputes: mark the payment "refunded" and remove unspent credit. Add an admin refund action, and add the new events to the setup and checks lists. | `backend/billing.py` (`handle_stripe_event`), `backend/routers/billing.py`, `backend/routers/admin.py`, `backend/ops/checks.py` (`STRIPE_EVENTS`), `backend/ops/stripe_setup.py` | Terms, sections 5.4, 10 | Before live payments, or a documented manual process |
| C12 | Say "renews automatically until you cancel" next to the Pro Bidder buttons, link the terms at checkout, and send a receipt email for renewals | `frontend/src/pages/app/Billing.jsx`, `backend/billing.py` | Terms, section 7 | Before live payments |
| C13 | Strip hidden image data on upload. Delete replaced or orphaned files, and files of closed accounts. | `backend/routers/uploads.py`, `backend/storage.py` | Privacy policy, sections 3, 9 | Within 90 days |
| C14 | Show only the supplier's company on public product listings, not their name or initials | `backend/serializers.py` (`product_out`) | Privacy policy, section 3 | Before launch |
| C15 | Self-host the fonts instead of loading them from Google | `frontend/index.html` | Privacy policy, sections 3, 7 | Before launch |
| C16 | Fix "Every email has a one-click unsubscribe link." | `frontend/src/pages/app/NotificationSettings.jsx:93` | Privacy policy, section 8 | Before launch |
| C17 | Fix overstated copy: reviews, video, photos, "address", "under $25,000", "Half price", and say that up to five invited contractors see project details | `frontend/src/pages/Home.jsx` (lines 97, 101, 105, 153–154), `SubTradeBids.jsx` (45, 219), `frontend/src/pages/app/Billing.jsx` (222) | Terms, section 3; privacy policy, section 5; item 5 | Before launch |
| C18 | Rename the home-page sample contractors and label them as examples. Rename the two close seed names. | `frontend/src/pages/Home.jsx:18–22`, `backend/seed.py` | Item 4 | Before launch |
| C19 | Two-factor sign-in for admin accounts | `backend/security.py`, `backend/routers/auth.py`, admin screens | Privacy policy, section 10 | Within 90 days |
| C20 | README: fix the unsubscribe sentence and describe `invite-admin` as the way to create the first admin | `README.md` | Privacy policy, section 8; launch step 2 | Done 2026-12-05 |
| C21 | Confirm email ownership at sign-up with a confirmation link, before account emails go out or the account can bid | `backend/routers/auth.py` (`signup`), `backend/models.py` (User), `frontend/src/pages/Login.jsx` | Privacy policy, section 10 (known gap); proof of consent under CASL | Within 90 days |

## Questions for your lawyer

1. Do Ontario's gift card rules (CPA 2002, O. Reg. 17/05) apply to bid credit sold to contractors, including sole proprietors? Would the answer change once the CPA 2023 is proclaimed?
2. Can we enforce "no refund of unused credit after 30 days" against businesses? Can we keep credit from an account closed for fraud?
3. CASL: are password resets, payment receipts, match notices and form confirmations commercial electronic messages at all? If they are, do they need an unsubscribe link under s. 6(6)?
4. CASL: what identification must a text message carry? Is a link to a page with our details enough?
5. CASL and PIPEDA: can HomeLynk collect consent for a financing partner to contact someone, or does the partner need its own? What must the consent box say? (CASL s. 10(2), section not verified.)
6. PIPEDA: is choosing a contractor enough consent to send them the homeowner's name, phone, email and town, or should the choose button say so explicitly?
7. Is our cross-border disclosure (Render, Stripe, Twilio, Google in the US) adequate under the OPC's guidance?
8. Competition Act: do the "Verified", "Insured" and "100% checked" claims, and sample contractors shown with stats, create misleading-representation risk? Please approve the rewrites in item 5.
9. Construction Act: what are a homeowner's holdback duties on a renovation contract? Does a HomeLynk project manager "checking each stage before a payment goes out" create liability? What agreement should project-management clients sign?
10. WSIB: please confirm the principal-liability wording and the statutory section. Should we require clearances from every sub bidding on general contractors' packages, given the sole-proprietor exemption for work done directly for homeowners?
11. ESA and TSSA: must electrical contractors' profiles or ads show their ECRA/ESA licence number? What checks are reasonable for gas contractors?
12. We have no general terms of use: HomeLynk's role as a platform, no agency, limits on liability, contracts being between homeowners and contractors. Please draft them.
13. Should we run an Ontario Business Registry search on the sample names and on "HomeLynk" itself, and check for trademark conflicts?
14. Is "Drawings, engineering and permit fees are extra, at cost" acceptable under the drip pricing rules?
15. Was the GitHub Pages exposure a breach of security safeguards that needs a record, if no personal information was published?
16. Beyond the 6-year tax rule, is there any reason to keep projects, bids or messages longer, for example limitation periods?

## Questions for your accountant

1. Should HomeLynk register for GST/HST voluntarily before launch or wait for the $30,000 threshold? Consider the input tax credits on Render, Stripe and Twilio costs, and the fact that most contractors can claim back the HST they pay.
2. Is bid credit a "gift certificate" for HST purposes (Excise Tax Act s. 181.2)? Should HST be charged on top-ups, as the code does, or on each bid fee when credit is used?
3. How should refunds of credit that included HST, and fees credited back, be handled? Are credit notes needed?
4. How should unused credit be carried (deferred revenue), given it never expires? When, if ever, can unused credit be recognized as income?
5. How should a $790 yearly Pro Bidder payment be recognized: over 12 months?
6. What must our Stripe receipts show for contractors to claim input tax credits?
7. Do we need to self-assess HST on services bought from US providers (Render, Twilio, Google) once registered?
8. Which records must we keep for 6 years (Stripe exports, the credit ledger, the payment table), and in what form?
9. The project-management fee page says "Plus HST". Confirm we must not show or charge HST before registering.

## Not verified in this session

- WebFetch couldn't reach laws-lois.justice.gc.ca or priv.gc.ca from this environment. Statutes and OPC pages were checked through search results.
- Section numbers we couldn't confirm are marked "section not verified": the criminal drip pricing provision, WSIA s. 141, the Construction Act release sections, and CASL s. 10(2).
- Not checked: Ontario project-management fee benchmarks, bid-fee benchmarks, trade floor rates, the Builders Ontario basement figures, whether Barrie is in Statistics Canada's index, and Render's log retention.
- Stripe's exact data locations.
