DRAFT - not legal advice. For review by an Ontario lawyer (and an accountant for tax points) before publishing.

# HomeLynk Bid Credit and Pro Bidder Terms

Effective date: [EFFECTIVE DATE]

> **Owner decisions before publishing**
>
> These terms are written the way we recommend you operate. Where the site works differently today, an owner note says so and names the code change (the C-numbers match "Code changes needed before these policies are true" in `docs/launch/decisions.md`). Decide each point below, make the text match, then delete this box and every owner note.
>
> 1. **Refunds of unused credit (section 5.4).** Recommended: refund a top-up within 30 days if you haven't bid since buying it, and refund all unused credit when an account closes. Other options are in `decisions.md`, item 6.
> 2. **Expiry (section 6).** Recommended: credit never expires, which is how the code works today. LEGAL VERIFICATION REQUIRED on whether Ontario's gift card rules could apply.
> 3. **Fees on packages that are pulled (section 5.1).** Recommended: credit back the fee whenever a package is closed, deleted or put on hold before it's awarded. Today the code does this only when three contractors flag a package (C10). Either make C10 or narrow section 5.1 to match the code.
> 4. **HST (section 8).** Whether HomeLynk is registered for GST/HST at launch, and whether HST belongs on the top-up or on each bid fee. TAX VERIFICATION REQUIRED.
> 5. **Prices.** Confirm $79 a month and $790 a year for Pro Bidder, the credit packs ($50, $100, $250) and the bid fee tiers.
> 6. **Notice of price changes (section 9).** Recommended: 30 days' email notice for Pro Bidder price changes.
> 7. **Disputes (section 10).** Confirm the approach. The code doesn't yet handle refunds or chargebacks from Stripe (C11).
> 8. **Auto-renewal notice at checkout (section 7).** The plan page doesn't yet say that Pro Bidder renews automatically (C12). Add this before taking real payments.
> 9. **Shutdown promise (section 5.6).** Recommended: promise to refund unused credit if HomeLynk stops operating.
> 10. **Suppliers.** Supplier accounts can't buy credit today. Decide whether suppliers will ever pay HomeLynk, for example for sponsored placements. If they will, write separate terms for that.

## 1. About these terms

These terms explain how bid credit, bid fees and the Pro Bidder plan work on HomeLynk. They apply to contractor accounts: general contractors and sub-trades. "HomeLynk", "we" and "us" mean [LEGAL ENTITY NAME], a business incorporated in [PROVINCE OF INCORPORATION], at [MAILING ADDRESS].

Posting a homeowner project or a trade package on HomeLynk is free. Only bidding on trade packages costs money.

Supplier accounts can't buy bid credit or Pro Bidder. If we start charging suppliers for anything, we'll publish separate terms first.

All prices are in Canadian dollars.

## 2. What bid credit is

Bid credit is a prepaid balance you use to pay bid fees on HomeLynk.

- One dollar of credit pays one dollar of bid fees. Credit is counted in whole dollars.
- You can use credit only for bid fees on HomeLynk. It isn't a bank deposit, it doesn't earn interest, and you can't transfer it to another account.
- You can't cash out credit, except as section 5 explains.
- Plan & profile shows your balance and your 25 most recent credit changes and payments. Ask us for your full history at any time.

A bid fee pays for sending your bid. It doesn't guarantee you'll win the work.

## 3. Prices

### Credit top-ups

| You pay | You get |
|---|---|
| $50 | $50 of bid credit |
| $100 | $100 of bid credit |
| $250 | $250 of bid credit |

HST is added to these prices if HomeLynk is registered for GST/HST (section 8).

### Bid fees: pay per bid

The fee depends on the package's contract value. That's the midpoint of the price range the general contractor posted. For example, a package posted at $8,000 to $14,000 has a contract value of $11,000.

| Contract value | Bid fee |
|---|---|
| Under $5,000 | $10 |
| $5,000 to $25,000 | $25 |
| Over $25,000, up to $100,000 | $49 |
| Over $100,000 | $95 |

### Pro Bidder

Pro Bidder costs **$79 a month** or **$790 a year**. The yearly price is the same as 10 monthly payments, so you get two months free. HST is added if HomeLynk is registered (section 8).

On Pro Bidder, your bid fees are:

| Contract value | Bid fee on Pro Bidder |
|---|---|
| Up to $25,000 | No fee, for as many bids as you like |
| Over $25,000, up to $100,000 | $25 |
| Over $100,000 | $48 |

Pro Bidder fees on bigger jobs are about half the pay-per-bid fees.

> **Owner note (remove before publishing):** Sources: `backend/billing.py` (`CREDIT_PACKS`, `PRO_PRICES`), `backend/pricing.py` (`PAY_PER_BID_TIERS`, `bid_fee`, `contract_value`, `PRO_FREE_UP_TO`, `PRO_MID_FEE`, `PRO_TOP_FEE`). A contract value of exactly $25,000 is "up to $25,000" in the code, so it costs $25 pay per bid and nothing on Pro. Exactly $100,000 is in the $49 (pay per bid) and $25 (Pro) tier. The site copy now says "up to $25,000" for the Pro Bidder limit, matching these terms. "Half price on bigger jobs" means half the pay-per-bid fee rounded up to the dollar: $25 against $49 and $48 against $95.

## 4. When we charge

- **Top-ups:** when you pay at checkout. The credit appears once the payment goes through.
- **Bid fees:** at the moment you submit a bid, from your credit. Every package shows its fee before you bid. The fee is fixed when you bid, even if the general contractor later changes the price range. If your balance doesn't cover the fee, the bid isn't sent and nothing is charged. Top up and try again.
- **Pro Bidder:** when you join, then automatically at the start of each month or year (section 7).

Card payments are handled by Stripe. We never see your full card number.

## 5. Refunds

### 5.1 Packages pulled before they're awarded

If a package is closed, deleted or put on hold before it's awarded, every bid fee paid on it comes back to your bid credit automatically. This includes packages pulled because contractors flagged the price as too low ("low-balled").

> **Owner note (remove before publishing):** A single contractor flag puts a package on hold, but fees are credited only after an admin confirms the low price (`backend/routers/projects.py`, `flag_package`; `backend/routers/admin.py`, `confirm_low_price`). No fee comes back when the general contractor closes or deletes the package, when an edited price range fails the price check and the package is held (`update_project`, `delete_project`), or when an admin closes it (`backend/routers/admin.py`, `close_package`). Either make code change C10 or replace the first sentence of 5.1 with: "If a package is put on hold because enough contractors flagged its price as too low, every bid fee paid on it comes back to your bid credit automatically." Until C10 is made, you can credit fees back by hand in the admin console.

### 5.2 Withdrawn bids

If you withdraw a bid, the fee isn't refunded. The site reminds you of this before you withdraw.

### 5.3 Bids that aren't chosen

If the general contractor awards the package to someone else, your fee isn't refunded. The fee paid for the chance to bid.

### 5.4 Unused credit

You can get a refund of a top-up within 30 days of buying it, as long as you haven't placed a bid since you bought it. Outside those 30 days, we refund unused credit only when your account closes (section 5.5).

We refund the full amount you paid for the credit, including any HST, to the card you paid with. We aim to process refunds within [PROPOSED: 10 business days] of your request. Your bank may take a few more days.

> **Owner note (remove before publishing):** This is the recommended policy. The other options are no refunds of unused credit, refunds of unused credit at any time, or refunds only when an account closes (see `decisions.md`, item 6). Refunds are manual today: refund the payment in Stripe, then remove the credit in the admin console with a note (README, "Not built yet"). A Stripe refund doesn't change HomeLynk's records by itself, and a `Payment` is never marked "refunded" (`backend/models.py`, `backend/billing.py`). Code change C11 fixes this.

### 5.5 Closing your account

If you close your account, we refund your unused credit within [PROPOSED: 30 days], to the card you paid with where possible. Credit we gave you free, for example as a promotion or a goodwill gesture, isn't refundable.

If we close your account because you broke our rules, for example by placing fake bids or committing fraud, we refund your unused paid credit minus any amount you owe us.

> **Owner note (remove before publishing):** There's no self-serve account closure yet. Admins can only turn an account off (`backend/routers/admin.py`). Handle closures by hand until code change C8 is made. Ask your lawyer whether you can keep credit from accounts closed for fraud (LEGAL VERIFICATION REQUIRED). The recommendation is to refund it, to keep things simple and avoid disputes.

### 5.6 If HomeLynk stops operating

If we stop operating HomeLynk, we'll refund all unused paid credit.

### 5.7 Pro Bidder

You can cancel Pro Bidder any time. It stays active until the end of the month or year you've paid for. We don't give partial refunds for the rest of that period (section 7).

### 5.8 Mistakes

If you're charged twice, or charged for credit you didn't receive, we refund the mistaken charge in full.

## 6. Expiry

Your bid credit doesn't expire.

> **Owner note: expiry analysis (remove before publishing)**
>
> CONFIRMED FACT: The code never expires credit. `User.credit_balance` has no expiry date, there is no expiry job, and credit history entries are only top-ups, bid fees, fee refunds and admin adjustments (`backend/models.py`, `backend/billing.py`).
>
> CONFIRMED FACT: Ontario's Consumer Protection Act, 2002 defines a "consumer" as an individual acting for personal, family or household purposes, not a person acting for business purposes ([CPA 2002, section 1](https://www.ontario.ca/laws/statute/02c30)). Under O. Reg. 17/05, a "gift card" is a voucher in any form, including an electronic credit, issued under a gift card agreement, which is a kind of consumer agreement (section 23). No supplier may enter into a gift card agreement that has an expiry date, and any expiry date is treated as if there were none (section 25.3) ([O. Reg. 17/05](https://www.ontario.ca/laws/regulation/050017)).
>
> CONFIRMED FACT: The Consumer Protection Act, 2023 (S.O. 2023, c. 23, Sched. 1) received royal assent on December 6, 2023, but e-Laws shows it as not yet in force, and no proclamation was found as of 2026-12-03 ([CPA 2023](https://www.ontario.ca/laws/statute/23c23)). The 2002 Act still applies.
>
> INTERPRETATION: Contractors and suppliers buy credit to win work, which is a business purpose. So the purchase likely isn't a consumer agreement, and the gift card rules likely don't apply, even to sole proprietors. Credit used only for HomeLynk bid fees may also fall outside the "gift card" definition altogether. LEGAL VERIFICATION REQUIRED, including whether the answer changes once the 2023 Act comes into force.
>
> RECOMMENDATION: Don't expire credit. It matches the code, it avoids the gift card question entirely, and the balances are small. If you want expiry later, expire credit only after [PROPOSED: 24 months] with no account activity, give 30 days' email notice, and get your lawyer's sign-off first. That would need a code change. Ask your accountant how to carry unused credit on the books (TAX VERIFICATION REQUIRED).

## 7. Pro Bidder: renewal and cancellation

**It renews automatically.** Pro Bidder renews at the start of each month (monthly plan) or year (yearly plan), and Stripe charges the card on file each time, until you cancel. The price at renewal is the price at the time, and we'll give you notice of any change (section 9).

**Cancel any time.** Cancel in Plan & profile. You keep Pro Bidder until the end of the period you've paid for, then you go back to pay per bid. We don't give partial refunds for the rest of a month or year. You can rejoin any time.

**Card details.** You can update your card and see your invoices in the Stripe billing portal, linked from Plan & profile.

**Failed payments.** If a renewal payment fails, Pro Bidder stays on while Stripe tries the payment again. If it still can't be paid, Pro Bidder ends, you go back to pay per bid, and we email you.

> **Owner note (remove before publishing):** Confirmed in `backend/billing.py`: cancelling calls Stripe's `cancel_at_period_end` and records the end date (`cancel_subscription`). The `past_due` status counts as active. `canceled`, `unpaid` and `incomplete_expired` end the plan and send the "Your Pro Bidder plan has ended" email (`handle_stripe_event`). Stripe [keeps a subscription active to the end of the period](https://docs.stripe.com/billing/subscriptions/cancel) when it's cancelled at period end, and [invoices subscriptions automatically](https://docs.stripe.com/billing/subscriptions/payment) each period. Two gaps: the plan page (`frontend/src/pages/app/Billing.jsx`) doesn't say Pro Bidder renews automatically before someone pays, and HomeLynk only emails a receipt for the first payment (`complete_payment`). Code change C12 adds the renewal notice and a link to these terms. Also turn on Stripe's emailed receipts for renewal payments in your Stripe settings, and consider a reminder before each yearly renewal. In demo mode, cancelling switches to pay per bid at once, but demo mode is only for testing.

## 8. Taxes

Our prices don't include HST.

Once HomeLynk is registered for GST/HST, we add 13% Ontario HST at checkout on credit top-ups and Pro Bidder, and show it separately on your receipt with our GST/HST registration number. Until then, we don't charge HST. Bid fees paid from credit don't have tax added again.

> **Owner note (remove before publishing). TAX VERIFICATION REQUIRED for this whole section.**
>
> CONFIRMED FACT: Ontario's HST rate is 13% ([CRA GST/HST rates](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/charge-collect-which-rate/calculator.html)). A business is a small supplier, and doesn't have to register, while its taxable sales are $30,000 or less over four consecutive calendar quarters. If sales go over $30,000 in a single calendar quarter, the business must charge tax on the sale that took it over ([CRA, when to register and charge](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/when-register-charge)). A small supplier can register voluntarily, and generally must stay registered for at least a year before cancelling ([GST/HST Memorandum 2.3](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/2-3/voluntary-registration.html)).
>
> CONFIRMED FACT: The code adds tax only when `HOMELYNK_STRIPE_TAX_RATE_ID` is set (`backend/billing.py`, `_tax_rates`). `python manage.py stripe-setup --tax-rate` creates a 13% "HST" rate for Ontario that is added on top of the price (`backend/ops/stripe_setup.py`, `inclusive: False`). Stripe adds [exclusive tax rates](https://docs.stripe.com/billing/taxes/tax-rates) on top of the subtotal. The tax collected is saved on each payment (`Payment.tax_cents`).
>
> QUESTION FOR YOUR ACCOUNTANT: The CRA treats the sale of a gift certificate as not being a supply. Tax applies when the certificate is redeemed instead ([CRA publication on gift certificates](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/p-202/gift-certificates.html); Excise Tax Act section 181.2). If bid credit is treated the same way, HST belongs on each bid fee, not on the top-up. The code charges it on the top-up. Ask whether that's right, or whether the model needs to change before you register.
>
> If you're not registered at launch, leave `HOMELYNK_STRIPE_TAX_RATE_ID` unset, and change "plus HST" on the site to "HST extra once we're registered" or remove it. Today it appears in `frontend/src/pages/app/Billing.jsx`, `frontend/src/pages/SubTradeBids.jsx` and `frontend/src/pages/ProjectManagers.jsx`. Registered contractors can usually claim the HST they pay as an input tax credit. Ask your accountant whether your receipts carry everything they need for that.

## 9. Price changes

We may change credit pack prices, bid fees and Pro Bidder prices.

- New bid fees apply only to bids placed after we post the change. Credit you've already bought keeps its full dollar value.
- If we change the Pro Bidder price, we'll email you at least [PROPOSED: 30 days] before your next renewal at the new price. If you don't want to pay the new price, cancel before then.
- We'll post every change on the site, with the date it takes effect.

## 10. Questions, disputes and chargebacks

If you think a charge is wrong, contact us first (section 12). We'll reply within [PROPOSED: 5 business days] and fix any mistake under section 5.8.

If you dispute a card payment with your bank instead, the payment is frozen while the bank decides, and Stripe charges us a dispute fee (CA$15 per dispute in Canada, see [Stripe's Canadian pricing](https://stripe.com/ca/pricing)). While a dispute is open, we may hold back the disputed amount of credit, if you haven't spent it, and pause new bids from your account. If the bank decides in your favour, we remove the matching credit. If it decides in ours, we restore your account. We won't charge you the dispute fee.

> **Owner note (remove before publishing):** The code doesn't handle Stripe's refund or dispute events (`backend/billing.py`, `handle_stripe_event` acts only on checkout and subscription events). You'll learn about disputes from Stripe's emails and dashboard, then adjust credit by hand in the admin console. Code change C11 automates this. Decide whether to waive the dispute fee as written above (recommended) or pass it on.

## 11. The prices we show

The prices on HomeLynk are the full prices you pay. The only thing we add is HST, once we're registered. We don't add booking, processing or service fees.

> **Owner note (remove before publishing):** Under the Competition Act, a price that can't actually be paid because of fixed, obligatory charges or fees is false or misleading, unless the extra amounts are imposed by law, such as sales tax ([Competition Act, section 74.01(1.1)](https://laws-lois.justice.gc.ca/eng/acts/C-34/section-74.01.html); [Competition Bureau guidance on drip pricing](https://competition-bureau.canada.ca/en/node/662)). The criminal provision has a matching rule (section not verified). So "plus HST" is fine, but don't add any other mandatory fee unless it's included in the price shown. A 2026 Federal Court decision, Kuling v Ticketmaster, found the Act doesn't require a single all-in price, as long as no mandatory fees are hidden ([Gowling WLG summary](https://gowlingwlg.com/insights-resources/articles/2026/drip-pricing-after-kuling-v-ticketmaster)). That is a secondary source. LEGAL VERIFICATION REQUIRED.

## 12. Contact

Email: [PRIVACY CONTACT EMAIL]
Mail: [LEGAL ENTITY NAME], [MAILING ADDRESS]

> **Owner note (remove before publishing):** If you set up a separate billing inbox, use it here instead of the privacy contact email.

## 13. Changes to these terms

We'll post any change to these terms here with a new effective date. If a change affects what you've already paid for, we'll email you at least [PROPOSED: 30 days] before it takes effect.
