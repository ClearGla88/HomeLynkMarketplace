# Differences from the design screenshots

The design came as 48 screenshots in the email "Home Lynk Website". The email carried them only as 176-pixel-wide thumbnails; the full-size originals are OneDrive links, which the build environment's network blocked. Large headings, layout, colours and numbers were readable in the thumbnails. Most paragraph text was not.

So: layout, section order, headings, numbers and component structure follow the screenshots. Paragraph copy was written to fit the layout and the visible word shapes, and should be proofread against the full-size originals.

## From Aric's written spec ("HomeLynk app: instructions for the developer's AI")

These follow Aric's spec, which wins over the thumbnails and the first build.

| Area | Built |
|---|---|
| Colours | Orange `#E8521A`; `#B8400F` for small orange text on light backgrounds; black `#141414`; grey text `#5A5A58`; page `#F4F4F3`; white cards; dark sections `#0E0E0E` and `#1A1A1A`. Small orange text on dark sections stays `#E8521A`, because `#B8400F` is only 3.5:1 on `#0E0E0E`. |
| Fonts | Archivo at width 125 and weight 800 for headings, Public Sans for body text, IBM Plex Mono for labels. "Bold, wide" was read as Archivo's widest width (125); the page files would confirm it. |
| Heading size | The largest hero size went from 5.6rem to 4.9rem, because wide Archivo runs about 20% wider than Archivo Black. From 1200px wide, the home headline breaks into the six lines of the design. |
| Top menu | Homeowners, Contractors, Budget, Financing, Project managers, Sub-trade bids, Suppliers, Log in and a filled orange button. |
| Phones | Only "Contractors" and the orange button show next to the logo; every page is linked from the footer, which now also has "Log in". Tablets (561–1140px) keep a menu button for the other links. On the Project managers page the phone button reads "Consultation", because "Request a consultation" doesn't fit. Below 381px the logo shows the house mark without the word "HomeLynk". |
| Budget planner | Members only. Logged-out visitors see "Log in to use the budget planner" with "Create a free account" and "Log in"; after logging in they come back to the planner. The cushion defaults to 15%. |
| Name | HomeLynk everywhere. |
| Error messages | Visitors never see "server" or "backend": a lost connection reads "We couldn't connect. Check your internet connection, then try again." |

Contrast: white text on the `#E8521A` button is 3.7:1. That passes WCAG AA for large text and for the button's shape, but not the 4.5:1 for small text. If Aric wants AA everywhere, the fix is darker button text or `#B8400F` buttons (5.6:1).

## Could not match

| Area | What's different | Why |
|---|---|---|
| All photos | Art-directed placeholders instead of photographs | Originals not available (Unsplash and OneDrive blocked). Drop JPGs into `frontend/public/photos/`; see README for names. |
| Footer | "Photos via Unsplash" credit omitted | No Unsplash photos ship. Add it back when you add them. |
| Paragraph copy | Written to fit, not transcribed | Unreadable at thumbnail size. |
| Exact sizes and spacing | Estimated by eye | No measurements possible from thumbnails. Colours are exact: they come from Aric's spec (see below). |
| Fonts | Archivo (width 125, weight 800), Public Sans (body), IBM Plex Mono (labels, step numbers) | Set to the requested fonts; the screenshot fonts couldn't be verified. |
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
| Sub-trade bids | Pay-per-bid tiers $10 / $25 / $49 / $95 (Aric's spec; the screenshots showed $99) | "from about $29 up to $99" |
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
| Budget planner requires a HomeLynk account | The current brief makes the planner members-only. |
| Pay-per-bid tiers are $10 / $25 / $49 / $95 | The current brief supersedes the older $99 screenshot. |
| New-project message says contractors "show up here, and we'll email you" | Matches what the app does: the dashboard updates and an email goes out when a contractor is interested. |
| "Where these numbers come from" lists HomeLynk planning ranges generated from the API | The screenshot cited outside cost guides I couldn't read or verify; inventing citations would be wrong. |
| Added: login page, 404 page, PM dashboard, add-on checkboxes in the planner, sticky total bar on phones | Needed for a working app; not shown in the screenshots. |
| Added in the second release: admin console, plan and billing section, demo checkout and payment-return pages, forgot and reset password pages, notification settings | Needed for payments, verification and account recovery; not in the screenshots. They reuse the dashboard's type, colours, cards and tables. |
