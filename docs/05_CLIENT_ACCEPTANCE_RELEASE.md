# The Event House — client acceptance release workstream
Status: IN DEVELOPMENT (not approved for production). Keep this branch isolated from main.
The public site's existing editorial design, carousel, animations, and navigation are approved. Do not replace them or launch this branch without a live end-to-end test.

## Product promise and placement
The business differentiator is a **single coordinated source for event planning, design and the complementary products/services**. Convey this within the first homepage scroll: **one short editorial proposition**, followed by a beautifully composed, concise service/category presentation. Preserve the cinematic hero and elegant typography. Avoid a sprawling homepage grid or a long list over the hero photography. Do not call the brand a manufacturer or claim ownership of items/services not yet verified.

Suggested grouped service taxonomy, subject to final customer approval:
- Planning and design / event styling
- Décor and rentals
- Florals and balloons
- Lighting and sound
- Personalised items
- Table settings, including premium disposable tableware

Event types:
- Weddings
- Private celebrations: birthdays, dinners, anniversaries, proposals, baby showers
- Bar / Bat Mitzvah celebrations
- Corporate gatherings and galas
- Holiday events: **NOT CONFIRMED — do not publicly list until customer approves**
The 'event type' in the current GET-driven homepage enquiry bar stays backward-compatible (wedding/private/corporate/other). Add optional specific-occasion metadata inside the full enquiry form if it materially improves enquiries, preserving prior parameters.

## Agreed deliverable boundaries
Customer receives a high-quality, mobile-responsive website, gallery and service presentation; a curated catalogue with up to 30 **real customer-provided listings**; an enquiry basket and request-for-quotation flow (**no online payment**); and practical owner admin to review enquiries, maintain catalogue items, and prepare personalised quotations. Two consolidated design revision rounds. No unbounded CRM, accounting, payments, booking automation, marketing automation or custom ERP commitment.

## Priorities in strict order
1. **Real enquiry intake**: consent-aware validated HTTP submission from the website, stored durably and visible in authenticated admin. Stop displaying fake success if the request fails; implement safe retries/idempotency and anti-bot controls, with real-domain configuration. Preserve quote-basket IDs, quantities and request details.
2. **Owner workflow**: manage and search enquiries; generate/edit/safely save quotations; view selected items and quantities. Use the existing separate working admin prototype as a reference; do not assume it is already deployed/connected.
3. **Catalogue**: replace placeholder inventory with approved client records, maintain matching images/IDs, avoid overselling; catalogue editing should affect the website through a tested publish path. The client must supply product names, photos and quantities.
4. **Website messaging**: refined first-scroll value statement + grouped icons; use client-approved names/offerings, no invented event photos, stock claims or marketing promises.
5. **Acceptance tests and launch**: run build/tests; user journeys: browse > add mixed items > change quantities > enquiry with consent > server persistence > admin view > quote preparation > PDF or actual outbound email only once configured; mobile, accessibility and error states.

## Current architectural boundary (as verified in repo on 30 Nov 2026)
- Current main is a static source+generated site in `src/pages/`, `src/partials/`, `site/`, built by `node tools/build.mjs`.
- `site/assets/js/enquiry.js` currently intercepts submit, shows a DEMO reference, and sends **nothing**.
- `site/assets/js/products.js` is placeholder merchandise, not the client's stock.
- A standalone, **not integrated** FastAPI/SQLite admin prototype exists with local tests; do not present it as production. Consider a bounded staging integration and choose an appropriate persistent host deliberately, not a destructive frontend rewrite.
- GitHub repo currently **public**. Do not commit client private data, bank details, phone numbers, authentication secrets, or raw emails.
- Do not add infrastructure charges, use live API keys, send external customer email, register domains or switch production hosting without explicit approval.
- Never silently override new changes to main or another agent's work.

## Release gates / remaining inputs
- Brand/logo, source photography and licensing confirmed by customer or marked obviously as placeholders in private review only.
- Initial product inventory up to 30 listings, categories, photos and quantities.
- Business details, service area, contact and public legal/privacy wording.
- Delivery inbox and email provider configuration, if email sending is part of acceptance.
- Domain registrar ownership / DNS; the client has agreed to `the-event-house.ch` but registration and DNS remain to verify.
- Secure staging admin with persistent storage, tested backup and protected APIs.
- Actual (not mock) end-to-end enquiry, quote and content update successfully tested in a browser.

## Progress / reporting rules
Work on `release/client-acceptance-2026-12-01` only and produce code + test evidence as discrete commits. No direct writes to `main` and no deployment to a live client domain. On each work session, read latest branch head, avoid conflicts, record what was actually implemented/tested and blockers. Distinguish verified from planned.
