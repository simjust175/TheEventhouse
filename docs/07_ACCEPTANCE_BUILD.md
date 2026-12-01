# The Event House — client acceptance build (December 2026)

Branch `feat/client-acceptance-core`, proposed into `release/client-acceptance-2026-12-01`.
Nothing here is deployed, nothing sends email, and nothing is merged into `main`.

## What changed, in one paragraph

The public site now sends real enquiries. A small FastAPI + SQLite service (`server/`)
stores them durably, shows them to the owner in the private admin, and turns the
customer's basket into a draft quotation in one click. The same service serves the
static site, so the site and the API share an origin with no CORS. The approved
design, hero and animations are unchanged. The only visible public changes are the
service list and a few labels on the enquiry form, collection tabs and homepage
feature row.

## Running it locally

```powershell
cd server
py -m venv .venv; .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:TEH_ADMIN_PASSWORD = "<your own 12+ character password>"
python -m uvicorn app:app --host 127.0.0.1 --port 4870
```

- Site: http://127.0.0.1:4870/ · Admin: http://127.0.0.1:4870/admin/ (user `owner`).
- To load the website's current 18 pieces into the inventory: Admin → Inventory → **Import site catalogue**, then **Publish**.
  Imported pieces are flagged as placeholders until the studio replaces names, photos, prices and quantities.
- After editing `src/`, rebuild the HTML with `node tools/build.mjs`.
  After editing `site/assets/js/products.js`, refresh the seed with `node tools/export-catalogue-seed.mjs`.

The site still works as a static deployment. With no backend, the catalogue stub keeps
the built-in pieces, and the form says plainly that the enquiry has **not** been sent.
It never fakes success.

## 1. Enquiry intake

| Concern | How it is handled |
|---|---|
| Real submission | `POST /api/public/enquiries` (JSON). Success is shown only when the server returns a reference such as `EH-2612-9QLTY`. The basket is cleared only then. |
| Durable storage | SQLite in WAL mode. Each enquiry is linked to a contact and has one row per requested piece in `enquiry_items`, with a snapshot of the name, category and quantity. |
| Duplicates | Each attempt has an `Idempotency-Key`, backed by a unique index and a payload hash. A retry returns the original reference. Re-using a key with different content is refused (409). The concurrent-submission race is tested. |
| Validation | Mirrored on server and client, with field-level errors (422) mapped back onto the form. Required fields: name, valid email, type, consent. Dates may not be in the past. Lengths are capped. Body limited to 64 KB, JSON only. |
| Anti-spam | Signed form token (24 h). Same-origin check (or the `TEH_PUBLIC_ORIGINS` allow-list). Rate limit per client (5 per 10 min, 20 per day) keyed by a salted hash, so no raw IPs are stored. A honeypot field, too-fast submissions (< 3 s) and messages with more than 3 links are **quarantined, not rejected**. The sender sees the normal confirmation, while the owner can review and release them under "Held as spam". |
| Error handling | Separate honest messages for: could not reach the studio (not sent), sent but unconfirmed (do not resend), rate limited, intake closed, origin refused, too large. The basket is kept in every failure case. |
| Consent | Consent is required. The server stores `consent_at` and the privacy-wording version (`draft-2026-12`). The wording is still marked "to confirm". |
| Backward compatibility | `enquiry.html?type=wedding\|private\|corporate\|other&date=…&guests=…` still prefills the form, exactly as the homepage bar sends it. |
| Kill switch | `TEH_PUBLIC_INTAKE=0` closes intake (503), and the form then says so. |

## 2. Owner admin (smallest secure version)

The existing private admin prototype was imported unchanged first (commit `aac60fa`), then extended.
It already had PBKDF2 passwords, HttpOnly server-side sessions, CSRF on writes, login throttling,
contacts, quotes with VAT, revisions, PDF export, events and stock-holding rules.

New in this release:
- **Enquiries:** the list shows the reference and the number of pieces requested, plus a "Held as spam" filter. The drawer shows the requested pieces with availability on the event date, the consent record, internal notes, and release or mark as spam.
- **Prepare quote:** builds a draft quotation from the basket at inventory prices. The owner edits it, exports the PDF and marks it sent manually. No email is sent.
- **Catalogue:** inventory items carry their website fields (category, blurb, details, published, featured, order).
  - **Publish** creates a numbered, immutable catalogue version that the site loads live. **Live version** rolls back to any earlier version, or to the built-in catalogue.
  - Only images referenced by the live catalogue are publicly served. Unpublished uploads stay private.
  - Basket quantities are capped at the quantity the studio owns.
- Admin and API responses are `noindex`, framed nowhere (`X-Frame-Options: DENY`) and covered by a strict CSP.

## 3. Event and service taxonomy

- The services on the enquiry form are planning, design, styling, décor & furniture rentals, florals, balloons, lighting & sound, personalised items, and table settings & premium tableware.
- An optional "specific occasion" covers wedding, engagement, birthday, anniversary, private dinner, baby shower, bar/bat mitzvah, corporate, gala and other.
- The broad occasion (wedding / private / corporate / other) stays the compatibility key.
- The homepage feature row now names the all-in-one scope (Planning & design · Florals & balloons · Décor & rentals · Lighting & sound · Table settings · Personalised details). The hero is untouched.
- Holiday events are **not** listed, as required.

## 4. Partner commissions

Architecture and data boundary only. See `docs/08_PARTNER_REFERRALS_ARCHITECTURE.md`. No partner tables, UI, routing or emails were built.

## Test results (this branch, local, 1 December 2026)

| Suite | Result |
|---|---|
| `server` pytest (API, security, idempotency, concurrency, quarantine, rate limit, migration, catalogue, quote from basket) | **21 / 21 passed** |
| `tools/e2e-acceptance.mjs` (real browser against the real backend: desktop + 390 px journeys, failure states, admin review → quote → PDF, catalogue publish/rollback) | **60 / 60 passed** (`qa/acceptance/results.json`) |
| `tools/interaction-test.mjs` desktop 1440 | **37 / 37** |
| `tools/interaction-test.mjs --mobile` 390 | **36 / 36** |
| `tools/verify-forms.mjs` (pickers, calendar, time zones, GET hand-off, sheets, no-JS) | **178 / 178** |
| `tools/verify-carousel.mjs` | **80 / 80** |
| `tools/verify-motion.mjs` | **68 / 69**: see note |
| `tools/verify-refine.mjs` | **85 / 85** |
| `node tools/build.mjs`, `export-catalogue-seed.mjs --check` | no drift |

Note on `verify-motion`: the one failure is the 390 px frame-rate budget under 4× CPU
throttling (p95 below 60 ms). On this test machine the **unchanged base commit
`22cc573` fails the same check by a wider margin**: 19–20 fps and p95 133 ms, against
22 fps and p95 116 ms on this branch, both run alone. It is a property of the machine,
not a regression. This release changes no motion code. Desktop holds 59 fps (p95 17 ms),
and every hero, parallax, carousel and morph check passes. Re-check on the reference
machine used for `03_MOTION_REFINEMENT.md`.

The QA scripts in `tools/` now expect the **backend** on port 4600, not the plain static
server, because the enquiry checks require a real reference:

```bash
cd server && TEH_ADMIN_PASSWORD=… TEH_INTAKE_LIMIT_10MIN=100 TEH_INTAKE_LIMIT_DAY=500 \
  python -m uvicorn app:app --port 4600
TEH_E2E_PASSWORD=… node tools/e2e-acceptance.mjs --base http://127.0.0.1:4600/
```

## Missing for a live launch

1. **Hosting with persistent storage.** The service needs a small always-on host with a disk for SQLite and uploads, plus HTTPS. Cloudflare Pages alone cannot run it. *(Needs approval and cost.)*
2. **Domain / DNS** for the public site and the admin. *(Needs approval.)*
3. **Owner notification of new enquiries.** No email provider is configured, so today the owner must open the admin. *(Needs provider choice and approval.)*
4. **Final privacy wording and privacy-notice page.** Swiss nFADP: who receives data, retention, contact. The consent text is still tagged "to confirm".
5. **Real catalogue:** the studio's own pieces, photos, prices and quantities (the imported 18 are placeholders).
6. **Backups** of `admin.sqlite3` and `uploads/`, with a tested restore.
7. **Set secrets:** `TEH_SECRET_KEY`, a strong owner password, `TEH_SECURE_COOKIES=1`, and `TEH_TRUST_PROXY=1` only behind a trusted proxy.
8. CAPTCHA only if spam gets through the current guards (Turnstile would be the light option).
9. The admin's "Website content" drafts are not yet wired into the site copy. The catalogue is the only live link.

## Decisions requiring the owner's approval

- The hosting provider and plan (cost), and the domain.
- Turning public intake on in production (`TEH_PUBLIC_INTAKE=1`) once the privacy wording is final.
- The email provider for owner notifications (and later, customer acknowledgements).
- Whether to commission Partner Referrals Phase 1B as a separate add-on.
- Final privacy and consent wording.
