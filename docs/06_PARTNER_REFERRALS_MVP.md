# The Event House — partner referral option (proposed, NOT approved as included scope)

Status: PRODUCT PROPOSAL ONLY. Do not build or announce it as included in the CHF 3,500 project without owner's explicit go-ahead. Keep the main enquiry/quotation system as the release priority. No marketplace, online checkout, multi-tenant vendor portals, payment processing or revenue splitting.

## Goal and promises
A customer can browse services offered directly by The Event House and selected partner vendors (e.g. florist, balloons, lighting). They make **one enquiry/request for quotation** via the existing website, not an instantly confirmed purchase. A participating vendor receives only the partner-specific request details, contacts the customer directly, quotes/fulfils the service and receives the customer payment. Gittel is credited with a pre-agreed percentage on the vendor's completed booking. Her participation is limited to onboarding the vendor/agreeing terms and reviewing commissions.

This is an enquiry-to-referral system, NOT a self-service marketplace; do not say “order confirmed” or “purchase complete”.

## Suggested minimal data/UX
- In the admin, maintain private Partner records: business name, service categories, contact inbox, commission percentage, active/inactive status, accepted terms version, optional notes.
- Catalogue/service item has fulfilment_type = 'in_house' | 'partner' and, when partner, a partner ID. Publicly say “fulfilled by a trusted partner” where relevant, but do not publish partner identities or make partnership claims without approval.
- Existing customer basket can mix in-house and partner services. Preserve quantities, event date, details and consent.
- On successful submission: save one immutable parent enquiry and separately idempotent PartnerReferral records per partner. Send an email to each partner containing only items relevant to that partner, event detail and the customer's approved contact information. Do not forward other partners' items, unnecessary personal data, internal commission percentage, or admin-only notes.
- Partner email: reference ID; what customer requested; reply-to/customer contact; optional signed expiring link to **Accept / Decline** and later **Report booked or not booked**, booking value, booking date. Never require vendor account registration in V1.
- Customer confirmation: “Your enquiry has been sent. The relevant partner may contact you. This is not a confirmed booking; prices/availability are confirmed directly.” Show partner service names where appropriate.
- Admin: partner referral status Requested > Acknowledged > Quoted > Booked / Lost > Paid / Commission due / Settled; one concise ledger with referral ID, partner, item, booking value, fee %, commission owed, verification note.
- Never calculate commission on an enquiry merely being submitted. Commission is due only after a defined business trigger (e.g. customer paid vendor), as established by written agreement. Provide monthly summaries and manual reconciliation.

## Key reality checks
1. Referral fees are not self-enforcing. Vendors need a written agreement that defines commission base (gross/net, taxes/discounts), when it becomes payable, refunds/cancellations, reporting, settlement cycle, audit/verification and customer handoff responsibilities.
2. The website must tell customers clearly, in the enquiry form and privacy notice, which type of partner may receive their contact details and why, and collect any required consent. Respect Swiss data protection and other applicable law. Do not share without appropriate notice/permission.
3. Deliverability and accountability need properly configured transaction email, verified domain, delivery status/error handling, retries, opt-out of partner routing, and administrative audit trail. Never fake email dispatch.
4. A missed vendor reply requires either a notification or a fallback route, otherwise the customer experience is unreliable. No need for a full vendor dashboard.
5. Secure signed links are single-purpose, expiring, rate-limited and do not expose third-party or customer data to unrelated parties.
6. Using direct vendor customer payments avoids payment processing, PCI compliance and split payout flows. No shopping cart "checkout".

## Suggested phased delivery
- Phase 1 (contracted launch): customer website, approved event/service categories, real enquiry + owner/admin quote workflow; some services can be recorded as 'partner requested' in Gittel's dashboard without automatically forwarding until terms and vendor data are supplied.
- Phase 1B (small separately approved add-on): partner directory + automatic referral email + acknowledgement link + status/commission ledger. This is the smallest credible hands-off option.
- Later only if real demand: vendor self-service quotation system, API integrations, consolidated payment/cart checkout or automated settlement. Do NOT include by default.

## Acceptance tests for Phase 1B
- A mixed enquiry routes only the relevant items to each partner; the base enquiry persists once; no duplicate notifications on retries.
- Vendor acknowledgement works from expiring token; forged or expired tokens are rejected.
- Customer knows no booking/payment is confirmed on submission.
- Booked-value and commission calculation respect configured rates, cancellations and zero values; statuses persist.
- Email failures are visible and retryable, not shown as sent.
- No customer email/data in public git, logs, links or error messages.
- Mobile, privacy notice and accessibility checked.

## Decisions Gittel must make before activation
- Which specific vendors are participating and their emails?
- Fixed commission % per vendor and whether it applies to tax/discounts?
- Is the customer contracting and paying vendor directly? (recommended yes)
- Is she comfortable with a partner contacting clients directly and being named?
- Will the vendor report bookings honestly and send verification/settlement statements?
