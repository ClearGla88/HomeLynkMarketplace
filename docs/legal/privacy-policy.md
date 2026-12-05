DRAFT - not legal advice. For review by an Ontario lawyer (and an accountant for tax points) before publishing.

# HomeLynk Privacy Policy

Effective date: [EFFECTIVE DATE]

> **Before publishing (owner checklist).** Notes marked "Owner note" show where the site doesn't yet do what this policy says, or where you still have to choose something. Either make the code change named in the note (the numbers match "Code changes needed before these policies are true" in `docs/launch/decisions.md`) or change this policy. Then delete every owner note and Appendix B. Fill in every square-bracket placeholder. The placeholders that start with "PROPOSED" are suggested retention periods for you to confirm. Slots marked [OWNER TO CONFIRM] are services and settings you still have to choose. This is a draft for review by Ontario counsel, not a final policy.

## 1. Who we are

HomeLynk is a renovation marketplace for Barrie and Simcoe County, Ontario. It connects homeowners with contractors, lets general contractors post trade packages for sub-trades to bid on, and shows suppliers' products to people planning a renovation.

HomeLynk is run by [LEGAL ENTITY NAME], a business incorporated in [PROVINCE OF INCORPORATION]. In this policy, "HomeLynk", "we" and "us" mean [LEGAL ENTITY NAME]. Our mailing address is [MAILING ADDRESS].

Our privacy officer is [PRIVACY OFFICER NAME AND TITLE]. They are responsible for how we handle personal information. You can reach them at [PRIVACY CONTACT EMAIL] or by mail at the address above.

We follow Canada's private-sector privacy law, the Personal Information Protection and Electronic Documents Act (PIPEDA), which covers our commercial activities in Ontario ([OPC: provincial laws and PIPEDA](https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/legislation-related-to-pipeda/provincial-legislation-deemed-substantially-similar-to-pipeda/)). Appendix A shows how this policy lines up with PIPEDA's 10 fair information principles.

## 2. What this policy covers

This policy covers the HomeLynk website and app, the forms on it, and the emails and text messages we send. It explains what we collect, why, who we share it with, how long we keep it, and the choices you have.

## 3. What we collect

We collect only what we need to run HomeLynk. What that is depends on how you use it.

### Everyone who visits

- **Technical logs.** Like most websites, our servers and our hosting provider record technical details of each visit: your IP address, the time, the page requested and your browser type.
- **Abuse limits.** To stop people guessing passwords or flooding our forms, we count recent requests by IP address, and for sign-in and password reset, by email address. These counts are kept in memory only, for up to about 24 hours, and are wiped whenever the server restarts.
- **Product views.** When a supplier's product is shown on the budget page, we add one to that product's view count. We use your IP address only to make sure reloading a page can't inflate the count. We don't store the IP address with the count. Clicks are counted with no IP address at all.
- **Calculators.** The financing and project-management calculators work without an account. The budget planner needs a free account. We don't save what you type into any of them.
- **Fonts.** Our pages load fonts from Google Fonts. This means Google receives your IP address and basic browser details when you visit. See section 7.

> **Owner note (remove before publishing):** Code change C15 (self-host the fonts) removes the Google Fonts request. If you make it, delete the "Fonts" bullet here and the Google rows in sections 5 and 7. Also confirm how long Render keeps server logs on your plan, and add that period to section 9.

### Homeowners

- **Your account:** name, email address, password (stored only in hashed form, never in plain text), town, and phone number if you give one.
- **Your projects:** the title, type of project, size, town, description, budget range and timeline you enter. Don't put your street address or other private details in the description. Contractors you're matched with can read it.
- **Your matches:** which contractors were invited to your project, which you chose, and messages sent through HomeLynk.
- **Your settings:** whether you want emails and texts from us.
- **Account activity:** when you created the account and when you last signed in.

### Contractors (general contractors and sub-trades)

Everything listed for homeowners, plus:

- **Your business profile:** company name, trade, specialties, the towns you serve, years in business, case studies, typical reply time and phone number.
- **Verification:** the badges we've given you (business registration, insurance, licence, WSIB, reviews) and the expiry dates of your insurance and WSIB clearance. To get verified, you email us documents such as your certificate of insurance, WSIB clearance and trade licence. Those documents stay in our business email inbox. We don't upload them into the app.
- **Trade packages** you post as a general contractor: scope, trade, size, town, price range and timeline.
- **Your bids:** the amount, your message, the bid fee and the outcome.
- **Billing:** your plan, your bid credit balance and every change to it, and a record of each payment: the amount, tax, status and date. Payments are made through Stripe. We never see or store your full card number. We store the customer and subscription reference numbers Stripe gives us.

### Suppliers

Everything listed for homeowners, plus:

- **Your company name** and the products you list: name, category, offer, web link, photo and logo.
- **Performance:** how many times each product was shown and clicked. These are counts only and aren't linked to any visitor.

Your company name shows publicly next to your products.

> **Owner note (remove before publishing):** Today the public product listing also shows the supplier's personal name and initials (`backend/serializers.py`, `product_out`). Code change C14 limits it to the company name. Until it's made, add "and your name" to the sentence above.

### Photos and logos you upload

Photos and logos you upload are public: anyone with the link can see them. Image files can contain hidden details, such as where a photo was taken. Remove location data from your photos before you upload them.

> **Owner note (remove before publishing):** The site doesn't remove hidden image data (EXIF) and never deletes uploaded files (`backend/routers/uploads.py`, `backend/storage.py`). Code change C13 fixes both. When it's made, change the last sentence to "We remove hidden details, such as location, when you upload."

### People who fill in a form without an account

Our early access, sub-trade bidding, supplier, project management and financing forms ask for your name and email address. Depending on the form, they also ask for your phone number, town, company, trade and answers about your project, such as the type, budget, timing or how much you'd like to borrow. We also record whether you agreed to be contacted, whether you asked for updates, and when you sent the form.

### Messages we send you

We keep a copy of each email and text we send: who it went to, the subject, the full message and whether it was delivered. This lets us prove a message was sent, fix delivery problems and resend if needed.

> **Owner note (remove before publishing):** The stored copies include password reset links and admin invitation links (`backend/models.py` Notification, `backend/routers/auth.py`, `backend/ops/admin_setup.py`). The links expire, but code change C6 should remove them from the stored copy once the message is sent.

### Records of account activity

We keep an activity log of important actions, such as account creation, password resets, payments, plan changes, unsubscribes and every action our staff take in the admin console. The log records who acted, what they did and when. It doesn't record IP addresses.

## 4. How we use it

We use personal information to:

- run your account and keep you signed in;
- match homeowners with suitable contractors, and general contractors with sub-trades;
- share contact details when you choose a contractor or award a bid (section 5);
- run bid credit, bid fees, Pro Bidder and payments, and keep financial records;
- check contractors' insurance, WSIB clearance, licences and business registration;
- send messages about your account, projects, bids and payments;
- answer forms you send us, and send updates if you asked for them;
- protect HomeLynk and its users from fraud, abuse and low-balled job postings;
- meet our legal, tax and accounting obligations.

We don't use advertising trackers or analytics tools. We don't sell personal information.

If we want to use your information for a new purpose, we'll tell you first and ask for your consent where PIPEDA requires it ([PIPEDA Schedule 1](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/page-7.html), principle 4.2; clause not verified).

## 5. When we share it

### With the contractors and homeowners you choose

- **Homeowner projects.** We invite up to five contractors to your project. They see the project details (title, description, town, budget, size and timeline) but not your name or contact details.
- **When you choose a contractor.** You can choose up to three contractors. When you choose one, we send that contractor your name, phone number, email address and town, by email and, if they've turned on texts, by text message. Once sent, we can't take these details back, even if you later change your mind about that contractor.
- **Contractor profiles.** Homeowners matched with a contractor see the contractor's name, company, trade, town, years in business, case studies, reply time and badges. The contractor's phone number and email address are shown only once the homeowner chooses them.
- **Trade packages.** Contractors who can view a package see the general contractor's name and company and the package details. The general contractor sees each bidder's profile, bid amount and message. When a bid is awarded, we send the general contractor's phone number and email address to the winning sub-trade, and the general contractor can see the winner's contact details.

> **Owner note (remove before publishing):** This matches the code (`backend/routers/projects.py`: `MAX_INVITES = 5`, `MAX_CHOSEN = 3`, `choose_contractor`). The home page says "Pick up to three. Only they get your name, number and address" (`frontend/src/pages/Home.jsx:105`). HomeLynk never collects a street address, only the town. The home page also doesn't mention that up to five invited contractors read the project details first. Code change C17 fixes the copy.

### With a financing partner, only if you ask

If you fill in our financing form and agree, we pass the details from that form to [FINANCING PARTNER NAME] so they can contact you about a loan. They handle your information under their own privacy policy. HomeLynk isn't a lender.

> **Owner note (remove before publishing):** No partner is named on the site yet. Today the form's consent box lists "name, email, phone and town", but the form also collects the amount, project and timing (`frontend/src/pages/Financing.jsx`). Name the partner and list every field you'll share in the consent box (code change C2), or share only the four fields listed. Don't send any referrals until a partner agreement is signed.

### Inside HomeLynk

Our staff can see account and project information when they need it to run HomeLynk: to verify contractors, review flagged packages, answer questions and fix problems. Our project managers see project management requests. Form submissions are also emailed to our team inbox.

### With our service providers

We use these companies to run HomeLynk. They may handle your information only to provide their service to us. We list a provider here only once we use it.

| What they do for us | Provider | Where the information is stored and processed |
|---|---|---|
| Hosting for the website, app and PostgreSQL database | Render | Ohio, United States |
| Payments for bid credit and Pro Bidder. Card details go to Stripe, never to our servers. | Stripe [OWNER TO CONFIRM] | [OWNER TO CONFIRM] |
| Sending email | [OWNER TO CONFIRM: SMTP email provider] | [OWNER TO CONFIRM] |
| Text messages, only if you turn them on | Twilio [OWNER TO CONFIRM] | [OWNER TO CONFIRM] |
| Storing uploaded images (product photos and logos) | [OWNER TO CONFIRM: S3-compatible storage provider] | [OWNER TO CONFIRM: region] |
| Our business email inbox (form notifications, documents you email us) | [OWNER TO CONFIRM] | [OWNER TO CONFIRM] |

> **Owner note (remove before publishing):** Fill in each [OWNER TO CONFIRM] slot when you turn that service on, delete the rows for services you don't use, and sign each provider's data processing terms. Facts that may help:
> - [Render's regions](https://render.com/docs/regions) include no Canadian one.
> - Stripe's [Canadian privacy policy](https://stripe.com/en-ca/privacy) names Stripe Payments Canada, Ltd and Stripe, LLC (US). Confirm where your data is processed in Stripe's data processing agreement.
> - Twilio lists US processing in its [sub-processor list](https://twilio.com/legal/sub-processors).
> - For storage, Amazon S3 has a Canadian region, Canada (Central) in Montreal (`ca-central-1`, see [AWS's S3 endpoints](https://docs.aws.amazon.com/general/latest/gr/s3.html)), which keeps uploads in Canada.
> - The app accepts only images today (`backend/routers/uploads.py`). If you add document uploads, update the storage row.

### For legal reasons, or if the business changes hands

We may disclose information when the law requires it, for example to answer a court order, or when the law permits it, for example to protect someone's safety or to collect a debt. If we sell or merge the business, we may share information with the other party, under the conditions privacy law sets. That party must use it only for the purposes in this policy.

> **Owner note (remove before publishing):** LEGAL VERIFICATION REQUIRED. PIPEDA lists when information may be disclosed without consent and sets conditions for business transactions (sections not verified in this session). Ask your lawyer to confirm this paragraph.

## 6. Storage outside Canada

HomeLynk's website, app and database are hosted by Render in Ohio, in the United States. Render has no Canadian region. That means your information is stored and processed in the United States, and US courts, law enforcement and national security authorities may be able to access it under US law. Other service providers in section 5 may also process information outside Canada. When your browser loads our fonts, Google in the United States receives your IP address (section 7).

We stay responsible for your information when a provider handles it for us. We use contracts to require providers to protect it, though no contract can override another country's laws. This follows the Office of the Privacy Commissioner of Canada's (OPC) [Guidelines for processing personal data across borders](https://www.priv.gc.ca/en/privacy-topics/airports-and-borders/gl_dab_090127/). They treat sending information to a provider for processing as a use of the information, not a disclosure. They also expect the organization to stay accountable and to tell people their information may be processed abroad.

Ask our privacy officer if you have questions about how we handle information outside Canada.

## 7. Cookies

We use two cookies. Both are needed for the site to work, and we don't use any others.

| Cookie | What it does | How long it lasts |
|---|---|---|
| `homelynk_session` | Keeps you signed in. Scripts on the page can't read it. | Up to 7 days, or until you sign out |
| `homelynk_csrf` | Protects your account from forged requests sent by other websites. | Up to 7 days |

Both cookies are sent only to HomeLynk. Neither is used for advertising or tracking.

We don't use analytics, advertising or social media tracking tools. Google Fonts doesn't set cookies, but Google does receive your IP address, the address of the page and your browser details when your browser loads the fonts. Google says it doesn't use this to profile you or show ads ([Google Fonts privacy FAQ](https://developers.google.com/fonts/faq/privacy)).

We don't store anything in your browser's local storage. The app only removes a sign-in token that an older version of HomeLynk left there.

> **Owner note (remove before publishing):** The cookies' lifetime comes from `HOMELYNK_TOKEN_TTL_HOURS` (168 hours by default, `backend/settings.py`). Keep `HOMELYNK_COOKIE_SECURE` on for the live site so the cookies only travel over HTTPS. The app warns at startup if it's off.

## 8. Emails and text messages

**Account emails.** If you have an account, we email you about things that matter to your projects and bids, such as new matches, bids and awards. You can turn these off with the link at the bottom of each one, or in Notification settings.

**Emails we always send.** Password reset emails and payment receipts are always sent, even if you've turned emails off, because you need them to use your account.

**Text messages.** Texts are off unless you turn them on in Notification settings and give us a mobile number. We text only about important events, such as being chosen for a project or winning a bid. Reply STOP to any text to stop them. Message and data rates may apply.

> **Owner note (remove before publishing):** When someone replies STOP, Twilio stops delivering texts to that number (see [Twilio's opt-out keywords](https://support.twilio.com/hc/en-us/articles/223134027-Twilio-Support-for-Opt-Out-Keywords-SMS-STOP-Filtering)). HomeLynk doesn't hear about it, so the person's setting still shows texts as on (`backend/notifications.py`). Code change C5 updates the setting.

**Form confirmations.** When you send us a form, we email you a confirmation. We contact you about your request.

**Updates.** We send news and offers only if you ticked the box asking for them. Each of those emails has an unsubscribe link, and we act on your request within 10 business days, as Canada's Anti-Spam Legislation (CASL) requires ([CASL section 11, explained by the Government of Canada](https://ised-isde.canada.ca/site/canada-anti-spam-legislation/en/node/7)). We keep a record of when and how you gave consent.

Every email we send says who it's from and gives our mailing address.

> **Owner note (remove before publishing):** Several things here aren't true yet. They should be fixed before launch:
> - The email footer shows `HOMELYNK_MAILING_ADDRESS` only if you set it (`backend/notifications.py`). Set it to [MAILING ADDRESS]. Under the CRTC's regulations ([SOR/2012-36](https://laws-lois.justice.gc.ca/eng/regulations/SOR-2012-36/FullText.html)), the identification also needs a phone number, email address or web address. Code change C4 adds one.
> - Form confirmations (`backend/routers/leads.py`) and receipts have no unsubscribe link. Code change C4 adds one.
> - There's no way yet to unsubscribe someone who gave a form and ticked "updates", and no code sends them updates. If you email them from another tool, that tool must handle unsubscribes (C4).
> - The site stores only "yes/no" for consent, not the wording the person saw. Code change C3 records the wording.
> - Texts carry no sender identification beyond "HomeLynk" and a link (C4). LEGAL VERIFICATION REQUIRED on what CASL needs in a text.

## 9. How long we keep it

We keep personal information only as long as we need it for the reasons in section 4, or as long as the law requires. PIPEDA expects us to destroy, erase or anonymize information we no longer need ([PIPEDA Schedule 1, principle 4.5.3](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/page-7.html)). Then we delete it or remove anything that identifies you.

| Information | How long we keep it | Done automatically today? |
|---|---|---|
| Your account and profile | While your account is open. If you close it, we delete or anonymize it within [PROPOSED: 30 days], except the records below that we must keep longer. Accounts with no sign-in for [PROPOSED: 24 months] are closed after a 30-day email warning. | No (C7, C8) |
| Homeowner projects, matches and messages | [PROPOSED: 24 months] after the project is closed or awarded | No (C7) |
| Trade packages and bids | [PROPOSED: 24 months] after the package is closed or awarded. Bid fees stay in your credit history (next row). | No (C7) |
| Payment records, receipts and your bid credit history | 6 years from the end of the tax year they relate to, as the Canada Revenue Agency requires ([CRA record keeping](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/keeping-records/where-keep-your-records-long-request-permission-destroy-them-early.html)) | No, kept until deleted by hand |
| Copies of emails and texts we sent | Full message: [PROPOSED: 90 days]. Delivery record (recipient, type, status, date): [PROPOSED: 12 months]. | No (C6, C7) |
| Form submissions | [PROPOSED: 24 months] after our last contact with you. Financing requests: [PROPOSED: 90 days] after we pass them on. | No (C7) |
| Proof of your consent to updates | For as long as we send you updates, plus [PROPOSED: 3 years] | No (C3, C7) |
| Unsubscribe requests | Your email address and the date, kept for as long as needed so we don't email you again | Yes, for account emails |
| Activity log | [PROPOSED: 24 months] | No (C7) |
| Verification documents you email us | Deleted from our inbox within [PROPOSED: 30 days] after we record your badges and expiry dates | No, done by hand |
| Photos and logos | While the product is listed. Deleted within [PROPOSED: 30 days] after you remove it or close your account. | No (C13) |
| Records of privacy breaches | At least 24 months after we determine the breach happened, as the law requires (section 12) | No, kept by hand |
| Abuse-limit counts (IP addresses, email addresses) | Up to about 24 hours, in memory only | Yes |
| Your sign-in session | Up to 7 days | Yes |
| Database backups | Deleted information can remain in backups for [OWNER TO CONFIRM: up to 7 days, depending on your Render plan] | Yes, set by our hosting plan |

> **Owner note (remove before publishing):** Nothing in the code deletes old records today (`backend/models.py` has no retention fields, and there is no deletion job). Until code change C7 is made, run the deletions by hand on a calendar, or keep this table's promises small. Render's point-in-time recovery keeps 3 days of history on the Hobby workspace plan and 7 days on Pro and above ([Render Postgres backups](https://render.com/docs/postgresql-backups)). Confirm your plan and adjust the backup row.

## 10. How we protect it

We use safeguards that suit how sensitive the information is:

- Passwords are hashed. We never store them in plain text.
- Your session is kept in a cookie that scripts on the page can't read, and our forms are protected against cross-site request forgery.
- We limit repeated sign-in attempts, both from each IP address and against each account.
- Stripe holds card data. Card details never reach our servers.
- Every action our staff take in the admin console is written to an audit log.

No system is perfectly secure. If something goes wrong, section 12 explains what we do.

> **Owner note (remove before publishing):** Keep this list to what the code actually does. Known gaps:
> - There's no two-factor sign-in for admin accounts yet (README, "Not built yet"; code change C19).
> - Admins can see and export every form submission.
> - Sign-up doesn't check that the person owns the email address they give (code change C21).
>
> Add your own staff practices here: who has admin access, how you protect your laptop and inbox, and how you train anyone you hire.

## 11. Your choices and rights

**See your information.** You can ask us for a copy of the personal information we hold about you and how we've used and shared it. Write to our privacy officer. We'll answer within 30 days. If we need more time, up to another 30 days, we'll tell you why within the first 30. We won't charge you. If the law lets us refuse part of a request, we'll tell you why. (PIPEDA's timing rules are explained in the OPC's [interpretation bulletin on access](https://priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/pipeda-compliance-help/pipeda-interpretation-bulletins/interpretations_05_access).)

**Correct it.** You can change most of your details yourself in the app. For anything else, ask us. If we disagree that something is wrong, we'll note that you asked for the change.

**Withdraw consent.** You can turn off account emails with the link in any email or in Notification settings, turn off texts in Notification settings or by replying STOP, and unsubscribe from updates with the link in any update. Some messages, like password resets and receipts, are part of using your account, so the only way to stop them is to close your account.

**Close your account.** Ask our privacy officer to close your account. We'll delete or anonymize your information as section 9 describes.

> **Owner note (remove before publishing):** There's no self-serve "close my account" or "download my data" yet, and admins can only turn accounts off, not delete them (`backend/routers/admin.py`). Handle requests by hand until code change C8 is made.

**Complain.** If you have a concern, contact our privacy officer first. We'll look into it and answer you. If you're not satisfied, you can [file a complaint with the Office of the Privacy Commissioner of Canada](https://priv.gc.ca/en/report-a-concern/file-a-formal-privacy-complaint/file-a-complaint-about-a-business/instructions_pipeda/).

## 12. Privacy breaches

A privacy breach means personal information was lost, or accessed or disclosed without permission, because safeguards failed.

- **We keep a record of every breach** involving personal information we control, even small ones. We keep each record for at least 24 months after we determine the breach happened, as the Breach of Security Safeguards Regulations require ([SOR/2018-64, section 6](https://laws-lois.justice.gc.ca/eng/regulations/SOR-2018-64/section-6.html)).
- **We report serious breaches.** If it's reasonable to believe a breach creates a real risk of significant harm to you, we report it to the Office of the Privacy Commissioner of Canada and tell you as soon as we can ([PIPEDA section 10.1](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/section-10.1.html)).
- **What counts as significant harm.** The law includes bodily harm, humiliation, damage to reputation or relationships, loss of employment, business or professional opportunities, financial loss, identity theft, negative effects on your credit record, and damage to or loss of property. To judge the risk, we look at how sensitive the information is and how likely it is to be misused.
- **What we'll tell you.** We'll tell you what happened, what information was involved, what we've done about it, what you can do to protect yourself, and how to reach us. We may also tell other organizations, such as your bank, if they can help reduce the harm.

The OPC's [guidance on responding to a breach](https://www.priv.gc.ca/en/privacy-topics/business-privacy/breaches-and-safeguards/privacy-breaches/respond-to-a-privacy-breach-at-your-business/gd_pb_201810/) describes these steps.

## 13. Children

HomeLynk is for adults planning renovations and for businesses. It isn't directed at children, and you must be 18 or older to create an account. We don't knowingly collect information from children. If we learn we have, we'll delete it.

> **Owner note (remove before publishing):** Sign-up doesn't ask people to confirm they're 18 or older (`backend/routers/auth.py`, `frontend/src/pages/Login.jsx`). Code change C3 adds the confirmation.

## 14. Changes to this policy

We'll post any change here with a new effective date. If a change is significant, we'll email account holders at least [PROPOSED: 30 days] before it takes effect. If a change means using your information in a new way, we'll ask for your consent where the law requires it.

## 15. Contact us

Privacy officer: [PRIVACY OFFICER NAME AND TITLE]
Email: [PRIVACY CONTACT EMAIL]
Mail: [LEGAL ENTITY NAME], [MAILING ADDRESS]

---

## Appendix A: Mapping to PIPEDA's 10 principles

PIPEDA's principles are in [Schedule 1 of the Act](https://laws-lois.justice.gc.ca/eng/acts/P-8.6/page-7.html).

| Principle | What it asks of us | Where this policy covers it | Still to do (code change) |
|---|---|---|---|
| 4.1 Accountability | Name someone responsible. Stay responsible when providers handle the information. | Sections 1, 5 (providers), 6 | Name the privacy officer. Sign providers' data processing terms. |
| 4.2 Identifying purposes | Say why we collect information, at or before collection. | Sections 3, 4 | Link this policy from every form and from sign-up (C1). |
| 4.3 Consent | Get meaningful consent, and make withdrawing it easy. | Sections 5, 8, 11 | Record consent wording (C3). Name the financing partner and list shared fields (C2). Sync STOP (C5). |
| 4.4 Limiting collection | Collect only what's needed. | Section 3 | Show suppliers' company name only (C14). Stop loading fonts from Google (C15). |
| 4.5 Limiting use, disclosure and retention | Use information only for the stated purposes, and keep it only as long as needed. | Sections 4, 5, 9 | Retention jobs (C7). Remove links from stored emails (C6). Delete old uploads (C13). |
| 4.6 Accuracy | Keep information accurate enough for its purpose. | Section 11 (correction) | Expired insurance and WSIB badges already hide themselves. Nothing else to do. |
| 4.7 Safeguards | Protect information to suit its sensitivity. | Section 10 | Two-factor sign-in for admins (C19). Strip hidden image data (C13). |
| 4.8 Openness | Make policies easy to find and understand. | This whole policy | Publish it and link it from the footer (C1). |
| 4.9 Individual access | Give people their information on request. | Section 11 | Data export and account closure (C8). Handle requests by hand until then. |
| 4.10 Challenging compliance | Let people complain, and look into complaints. | Sections 11, 15 | Set up a log of privacy requests and complaints. |

## Appendix B: Where this policy comes from in the code (remove before publishing)

| Statement | Source |
|---|---|
| Account fields, project fields, bids, payments, credit history, form submissions, sent messages, activity log | `backend/models.py` (User, Project, Match, Bid, Product, Lead, Notification, Payment, CreditEntry, AuditLog) |
| Homeowner identity hidden from contractors until chosen; contact details revealed on choice or award | `backend/serializers.py` (`owner_summary`, `project_out`, `contractor_card`) |
| Up to 5 invited, up to 3 chosen; contact details emailed and texted on choice; fees credited back after 3 flags | `backend/routers/projects.py` (`MAX_INVITES`, `MAX_CHOSEN`, `choose_contractor`, `flag_package`) |
| Winner gets the general contractor's contact details | `backend/routers/bids.py` (award) |
| Emails, unsubscribe link, required emails, text opt-in and STOP wording | `backend/notifications.py` (`queue_email`, `notify_user`), `backend/routers/notifications.py` |
| Password reset and receipt always sent | `backend/routers/auth.py` (`forgot_password`), `backend/billing.py` (`complete_payment`) |
| Form fields and consent wording | `backend/schemas.py` (`LeadCreate`), `backend/routers/leads.py`, `frontend/src/pages/*.jsx` (`consentLabel`, `marketingLabel`) |
| Calculators don't store input | `backend/routers/tools.py` |
| Product view counting by IP, clicks without IP | `backend/routers/products.py` |
| Abuse limits held in memory, swept after 24 hours | `backend/ratelimit.py`, `backend/routers/auth.py` |
| Cookie names, lifetime, httpOnly, CSRF, Secure flag | `backend/settings.py`, `backend/security.py` |
| Passwords hashed, never stored in plain text | `backend/security.py` (`hash_password`) |
| Audit log of admin actions | `backend/audit.py`, `backend/routers/admin.py` |
| Uploads are images only, and public | `backend/routers/uploads.py`, `backend/storage.py` |
| Card data only at Stripe | `backend/billing.py` (Stripe Checkout) |
| Hosting on Render in Ohio (web service and PostgreSQL 16 database) | Owner's settled hosting facts, 2026-12-03 |
| Google Fonts is the only third-party request; no analytics | `frontend/index.html` (searched `frontend/src` for analytics and tracking code and found none) |
| Local storage only used to remove an old token | `frontend/src` (search for `localStorage`) |
| No age check, no terms or privacy checkbox at sign-up | `backend/routers/auth.py` (`signup`), `frontend/src/pages/Login.jsx` |
| Admins can deactivate but not delete accounts; leads export | `backend/routers/admin.py` |
