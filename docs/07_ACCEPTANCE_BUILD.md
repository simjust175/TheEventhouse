# The Event House — client acceptance build (December 2026)

Branch `feat/client-acceptance-core`, proposed into `release/client-acceptance-2026-12-01` (PR #1).
Nothing here is deployed, nothing sends email, and nothing is merged into `main`.

## Summary

- **Enquiries are real.** The public site sends enquiries to a small FastAPI + SQLite service (`server/`), which stores them durably.
- **Owner workflow.** The owner reviews enquiries in a private admin, drafts a quotation from the customer's basket and exports a PDF.
- **One origin.** The same service serves the static site, so the site and the API share an origin.
- **Release gates (second round):**
  - the form is closed unless explicitly opened;
  - placeholder or zero-stock pieces can't reach the website;
  - new enquiries can alert the owner by email, with the real delivery outcome recorded;
  - production refuses unsafe configuration;
  - backups are verified.
- **Design unchanged.** The approved design, hero and animations are as they were.

## Running it locally

```powershell
cd server
py -m venv .venv; .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:TEH_ADMIN_PASSWORD = "<your own strong password>"
$env:TEH_PUBLIC_INTAKE = "1"      # the public form is closed unless this is set
python -m uvicorn app:app --host 127.0.0.1 --port 4870
```

- **Addresses:** site at http://127.0.0.1:4870/, admin at http://127.0.0.1:4870/admin/ (user `owner`).
- **After editing `src/`:** run `node tools/build.mjs`.
- **After editing `site/assets/js/products.js`:** run `node tools/export-catalogue-seed.mjs`.
- **Deploying:** see `docs/09_DEPLOYMENT_RENDER.md`.
- **Client materials:** see `docs/10_CLIENT_CHECKLIST.md`.

## 1. Enquiry intake

| Concern | How it is handled |
|---|---|
| Closed by default | `TEH_PUBLIC_INTAKE` must be exactly `1` to accept enquiries. A missing value or anything else returns 503, and the form says enquiries are temporarily unavailable. |
| Real submission | Success is shown only when the server returns a reference (`EH-YYMM-XXXXX`). The basket is cleared only then. |
| Storage | SQLite (WAL). One row per requested piece, with name, category and quantity. Data survives restarts (tested). |
| Duplicates | Each attempt has an Idempotency-Key with a unique index and payload hash. A retry returns the same reference; the concurrent race is tested. |
| Validation | Server and client checks, with field errors mapped back onto the form. JSON only, 64 KB limit. |
| Anti-spam | Signed form token, same-origin check, per-client rate limits (keyed hash, no raw IPs). Honeypot, too-fast (< 3 s) and link-heavy submissions are **held**, not rejected: the sender sees the normal confirmation and the owner can release them. Held enquiries send no alert. |
| Errors | Distinct honest messages for: not sent, sent but unconfirmed, rate limited, closed, refused, too large. The basket and form contents are kept in every case. |
| Consent | Required. The timestamp and wording version (`draft-2026-12`, still to be finalised) are stored. |
| Compatibility | The homepage link `enquiry.html?type=…&date=…&guests=…` still prefills the form. |

## 2. Owner alerts

- **One record per enquiry.** Each saved, non-held enquiry creates one alert record in the same transaction, so a retried submission can't create a second alert.
- **Delivery.** After the response, the alert goes through Resend's HTTP API. The provider receives a per-enquiry idempotency key.
- **Content.** The reference, customer name, occasion, event date, number of pieces and a link to the admin. **No email address, phone or message text.**
- **Recorded outcome.** The real outcome is stored as `sent` (with the provider's id), `failed` (with the error) or `not_configured`. Without credentials nothing is sent, and the admin says "Not sent: email alerts are not set up". The owner can retry. Alerts interrupted by a restart in the last two days resume at startup.
- **Configuration.** Set `TEH_RESEND_API_KEY`, `TEH_NOTIFY_TO` and `TEH_NOTIFY_FROM`, plus `TEH_PUBLIC_BASE_URL` for the link. Tests use a mocked provider only. Customers are never emailed.

## 3. Catalogue gate

- **Readiness states.** Every inventory item is one of:
  - **Placeholder:** imported design sample, never published.
  - **Incomplete:** missing a website ID, category, photo or description, or (for rental pieces) a quantity of at least 1 or a price. The admin shows what's missing, and the item is never published.
  - **Ready:** published when marked "Show on website" and the owner presses Publish.
- **Rental vs made to order.** Rental pieces are counted: at zero stock they leave the website (out of stock) and the basket can't ask for more than the studio owns. Pieces ticked **Made to order** (florals, balloon pieces, personalised items, and partner-supplied pieces) need no stock count or fixed price, are never hidden or capped by stock, and show "Made to order: no stock check" in the enquiry. They are priced in the quotation.
- **Imported pieces.** The 18 current preview pieces arrive as unpublished placeholders with zero stock and zero price. Nothing about them reads as real.
- **Live re-check.** The live catalogue is re-checked against stock on every request. Archived, zero-stock or placeholder pieces disappear immediately, and basket caps follow the current quantity. This also applies after a rollback.
- **Preview mode.** With nothing published, the site shows its built-in preview pieces with the visible "placeholders" notice and no prices. The notice is hidden once a real catalogue is live.

## 4. Admin (smallest secure version)

- **Login and sessions:** PBKDF2 passwords (strength rule on first start and on reset), HttpOnly SameSite=strict sessions (Secure in production), CSRF plus origin checks on every write, and a login throttle per real client address.
- **Enquiries:** reference, pieces, held-spam filter, and a drawer with availability on the event date, consent, notes and the owner-alert status.
- **Quotes:** prepare a quote from the basket, then export a PDF. **VAT is never assumed:** a new install has no rate, each quote needs one until Settings records the studio's status, and at 0% the PDF shows no VAT line.
- **Catalogue:** readiness column, publish and rollback.
- **Settings → Download backup.**
- **Not connected:** "Website Content" saves drafts to an API that the public pages don't read. Website text changes are made in `src/pages`. This is documented as a limitation, not a launch blocker.

## 5. Security and operations

- **Behind a proxy:** the client address is read from the right-hand end of `X-Forwarded-For` (`TEH_TRUST_PROXY` hops) or from a trusted edge header. Visitors can't spoof it to dodge limits, and one guesser can't lock out the owner.
- **`TEH_ENV=production`:** the app refuses to start without `TEH_SECRET_KEY`, with demo data, without an allowed host name, or with the database outside a mounted persistent disk.
- **Allowed hosts:** requests for any Host other than `TEH_ALLOWED_HOSTS` and Render's own hostname get 400, so links in owner alerts and the origin checks can't be steered by a forged Host.
- **CI:** `.github/workflows/ci.yml` runs the backend tests on Python 3.12 (as on Render) and checks that `site/` and the catalogue seed match their sources. No secrets, no deploys.
- **Uploads:** JPG, PNG or WebP only, under 8 MB, Pillow-verified, stored under random names. Public copies are served only while they're in the live catalogue.
- **Backups:** `server/backup.py` uses SQLite's online backup, includes the uploads, and writes a manifest of SHA-256 checksums. Restore verifies everything first, takes a safety backup, refuses tampered archives, and can be staged to apply at the next start for Render.
- **`GET /api/system/check`** (signed in) shows what the running instance sees, without secrets.
- **Public repository:** all of it was scanned for secrets, key and database files, real emails, phone numbers and IBANs. Nothing was found; the only email is the GSAP licence header. Backups and the database are never committed.

## 6. Scope (CHF 3,500 project)

**Included:**
- The responsive website: home, services, gallery and collection.
- The enquiry basket and functional quotation requests.
- The owner admin, with quotation preparation and PDF export.
- Up to 30 initial client-supplied catalogue pieces.

**Not included:**
- Online checkout or payment.
- A marketplace, or partner referrals (Phase 1B, design only: `docs/08`).
- A CMS rebuild.
- Customer email.

## Test results (local; backend and acceptance 2 December 2026 at `a67ad7e`, site suites 1 December)

| Suite | Result |
|---|---|
| `server` pytest: intake, security, idempotency, quarantine, catalogue gate incl. made-to-order, alerts (mocked), proxy/host/CSRF/cookies, no public PII, VAT never assumed, production gates, restart, backup/restore | **41 / 41** |
| `tools/e2e-acceptance.mjs`: the seven-step acceptance journey in real Chrome against the real backend, fresh database, with the `tools/ops-drill.mjs` restart and restore drill (details below and in `docs/11`) | **96 / 96**: steps 2, 3, 6 PASS; 1, 4, 5, 7 INCOMPLETE only for staging and client items |
| `tools/interaction-test.mjs` desktop 1440 / mobile 390 | **37 / 37**, **36 / 36** |
| `tools/verify-forms.mjs` | **178 / 178** |
| `tools/verify-carousel.mjs` | **80 / 80** |
| `tools/verify-refine.mjs` | **85 / 85** |
| `tools/verify-motion.mjs` | **69 / 69** |
| `node tools/build.mjs`, `export-catalogue-seed.mjs --check` | no drift |

The site suites (interactions to motion) last ran on 1 December. No file in `site/` or `src/` has changed since. GitHub CI runs the backend tests and the build drift check on every push.

The browser acceptance run covers the following, on desktop and at 390 px:
- the customer journey: browse → add pieces → change quantities → event details → consent → submit → stored, with the exact basket;
- failure paths that keep input and never show success;
- a retry with a lost response that creates no duplicate;
- the owner journey: sign in → review → quote from basket → PDF;
- the catalogue gate: placeholder → incomplete → ready → publish → zero stock withdraws the piece → made to order stays requestable → rollback;
- the owner-alert status without credentials, and the backup download.

The motion suite's 390 px frame-rate check runs under 4× CPU throttling and depends on machine load. It passed in this run. In earlier runs it failed both on this branch and on the unchanged base commit (19–20 fps). This release changes no motion code.

**Verified locally only.** Nothing has run on Render, a real domain, real email delivery or a real phone. Those checks are the staging rehearsal in `docs/09_DEPLOYMENT_RENDER.md`.

## Before the website can go live

1. **Hosting (approval):** the Render instance and disk.
2. **Staging rehearsal:** the seven-step acceptance run and the ops drill on the staging commit (`docs/09`, *Staging acceptance run*).
3. **Client materials (`docs/10`):** final name and logo, the real catalogue (≤ 30 pieces with photos, prices and quantities), event photography, business contact details, privacy and consent wording.
4. **Domain and HTTPS (approval).**
5. **Resend domain verification and alert test (approval).**
6. **Open intake (approval):** set `TEH_PUBLIC_INTAKE=1`.
7. **Retire the old static deployment.** Its Cloudflare Workers build already fails on `main`, independent of this work.
