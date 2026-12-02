# Differences from the design screenshots

The design came as 48 screenshots in the email "Home Lynk Website". The email carried them only as 176-pixel-wide thumbnails; the full-size originals are OneDrive links, which the build environment's network blocked. Large headings, layout, colours and numbers were readable in the thumbnails. Most paragraph text was not.

So: layout, section order, headings, numbers and component structure follow the screenshots. Paragraph copy was written to fit the layout and the visible word shapes, and should be proofread against the full-size originals.

## Could not match

| Area | What's different | Why |
|---|---|---|
| All photos | Art-directed placeholders instead of photographs | Originals not available (Unsplash and OneDrive blocked). Drop JPGs into `frontend/public/photos/`; see README for names. |
| Footer | "Photos via Unsplash" credit omitted | No Unsplash photos ship. Add it back when you add them. |
| Paragraph copy | Written to fit, not transcribed | Unreadable at thumbnail size. |
| Exact sizes, spacing, colours | Estimated by eye | No measurements possible from thumbnails. |
| Fonts | Archivo Black (display), Inter (body), IBM Plex Mono (labels, step numbers) | Visually close to the screenshots; the actual fonts weren't identifiable. |
| Form labels | Small uppercase, per the brief | The screenshots look mixed-case. |

## Screenshot copy used where the brief differed

Where a heading was legible in a screenshot and the brief's version read like a misreading of it, the build uses the screenshot.

| Page | Built | Brief said |
|---|---|---|
| Nav | "Sub-trade bids" link (6th position) | "Get matched" (kept as the red CTA instead) |
| Home | Big projects deserve the right hands. | Your projects deserve the right hands |
| Home | Pay only when a homeowner picks you. | Not only when homeowner asks you |
| Home | Built by a working Barrie contractor who got tired of paying for the same lead five other companies were chasing. | …to get tired of paying for the same lead that other companies were chasing. |
| Home | Sample card "Basement finishing · Barrie" | Basement flooring · Barrie |
| Home | Four stats including "100%" | Three stats |
| Home | Verified Business / Verified Insurance / Verified Licence / Customer Reviewed | Business / Verified Insurance / Verified License / Customer Reviews |
| Home | Contractor bullets: Free to show interest, Never more than three, No long-term contract, Win on your work | [placeholder] |
| Sub-trade bids | Post a trade package. Get serious bids from verified subs. | Get a trade package… |
| Sub-trade bids | Real jobs, real ranges, real bids. Steps: Contractor posts the package, We check the price range, Verified subs pay to bid, Contractor awards the job | Real jobs, real bids. 01 We check the price range, 02 Verified subs pay to bid, 03 Contractors see the scope, 04 Contractor sees bids |
| Sub-trade bids | Pay-per-bid tiers $10 / $25 / $49 / $99 | "from about $29 up to $99" |
| Sub-trade bids | Credit note: fees come back when a package is low-balled | Note on credits for lost bids |
| Sub-trade bids | No low-ball cards: Before posting, If it's off, After posting, Over time | Start here, Subs can flag a package, Next step |
| Sub-trade bids | Sub-trade checklist ends with "Fewer bidders, better odds" | …no hidden fees |
| Suppliers | "Reach homeowners while they're setting the budget." is the Suppliers hero | Listed as a banner on the Contractors page |
| Suppliers | Right next to their estimate. | Right next to the estimate |
| Suppliers | Advertising that doesn't cost us trust. | Using that cost us trust |
| Suppliers | Who we're partnering with first. (12 chips incl. "Heating & cooling equipment") | Start with first (incl. "Framing & roofing equipment") |
| Suppliers | Talk to us about a placement. | Talk to us about placement |
| Project managers | Do it yourself, or have us manage it. | …or let us manage it |
| Project managers | 15% of the first $20,000, 10% on the rest | 10% / 5% [verify] |
| Project managers | Cards: Scope & budget, Vetting, Quotes, Contract, Oversight, Payments | Budget, Scoping, Quotes, Vetting, Overnight, Payments |
| Project managers | Four "who it's for" cards incl. Big projects and Busy households | Three cards incl. Busy homeowners |
| Homeowner app | My projects | Your projects |
| Contractor app | "Find work" with a "Bid board" eyebrow | Your work / Bid board |
| Contractor app | Ranges $9,000–$12,000, $6,000–$8,000, $14,000–$18,000 | $6,000 AU, $8,000, $14,000 |

## Brief copy kept over the screenshot

These are product decisions in the brief, so they win over the pre-launch screenshots.

| Built (brief) | Screenshot showed |
|---|---|
| Hero CTA "Get matched with a contractor" | Get early access |
| Nav CTA "Get matched" (home and budget) | Get early access |
| Early-access form button "Get matched" | Get early access |
| "What are you looking for?" field (added next to the screenshot's "When are you hoping to start?") | not present |
| Note card "Want a second pair of eyes?" | Want extra peace of mind? |
| Supplier mock: Your kitchen showroom, Your tile shop, Your appliance & lighting store | Your cabinet showroom, Your countertop shop, … |
| Footer adds "Submit a project" | not present |
| Financing option "Personal loan" (described as an unsecured home improvement loan) | Heading looked like "Home improvement loan" |

## Changed on purpose

| Change | Reason |
|---|---|
| Budget hero says "it's free" instead of "free with a HomeLink account" | The planner works without an account. |
| New-project message says contractors "show up here, and we'll email you" | Matches what the app does: the dashboard updates and an email goes out when a contractor is interested. |
| "Where these numbers come from" lists HomeLink planning ranges generated from the API | The screenshot cited outside cost guides I couldn't read or verify; inventing citations would be wrong. |
| Added: login page, 404 page, PM dashboard, add-on checkboxes in the planner, sticky total bar on phones | Needed for a working app; not shown in the screenshots. |
| Added in the second release: admin console, plan and billing section, demo checkout and payment-return pages, forgot and reset password pages, notification settings | Needed for payments, verification and account recovery; not in the screenshots. They reuse the dashboard's type, colours, cards and tables. |
