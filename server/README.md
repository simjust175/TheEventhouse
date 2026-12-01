# The Event House — enquiry service and private admin

FastAPI + SQLite service that receives the website's enquiries, serves the static site from `../site`, and hosts the owner's private admin at `/admin/`. It was imported from the standalone admin prototype and extended for the client-acceptance release. See `../docs/07_ACCEPTANCE_BUILD.md` for the release overview, test results and launch gaps.

- **Public enquiry intake:** `POST /api/public/enquiries`, **closed unless `TEH_PUBLIC_INTAKE=1`**.
  - Protected by a signed form token, idempotency key, origin check, rate limit and spam quarantine.
  - Each enquiry gets a reference (`EH-YYMM-XXXXX`) and its basket is stored line by line.
- **Owner alerts:** one email per new enquiry through Resend, but only when configured.
  - The email carries the reference, name, date and an admin link. No contact details or message are included.
  - The delivery outcome is stored and can be retried. Missing credentials are recorded as "not sent".
- **Catalogue publishing:** numbered versions that the site loads from `/assets/js/catalogue.js`, with rollback.
  - Placeholder and incomplete items never publish.
  - Zero-stock pieces leave the website at once.
- **Enquiry → quote:** the enquiry drawer shows availability on the event date and drafts a quotation from the basket.
- **Operations:**
  - Production startup gates (`TEH_ENV=production`).
  - Spoof-resistant client addresses behind proxies.
  - Verified backup and restore (`tools/backup.py`, `tools/restore.py`, Settings → Download backup).
  - `GET /api/system/check` for deployment checks.
  - Deployment instructions are in `../docs/09_DEPLOYMENT_RENDER.md`.

## What is functional

- **Protected owner login:** PBKDF2-SHA256 password hashing, server-side sessions with HttpOnly cookies, CSRF checks for writes, session expiry, login throttling, and safe logout.
- **Overview:** all figures and chart points query the database; upcoming events and recent enquiries link to records; search/notifications/navigation/quick actions are interactive. There are no fictional KPIs masquerading as live data.
- **Enquiries & Contacts:** create, edit, filter, search, view details; enquiry creation links to contacts.
- **Quotes:** draft, line items, quantity/CHF prices, discount, configurable VAT, precise server-side total calculations, revision history, PDF export, manual-sent/accepted states.
- **Events:** calendar/list, create/edit, status, location, links to clients.
- **Inventory:** create/edit items and pricing; overlapping rental date checks; requested and quoted stock does **not** hold availability; held and confirmed stock **does**. Updates to stock levels cannot invalidate existing holds.
- **Collections:** manage collections and associated products; covers can use already uploaded media. These records are not yet connected to the public website.
- **Media:** upload and view JPG/PNG/WebP images (max 8 MB), provide alt text, reference hosted HTTPS videos; deletion is blocked when images are used by collections or content.
- **Website Content:** manage section-specific drafts and published versions through an API. Actual public-site publishing awaits an explicit integration.
- **Reports & Settings:** real counts and conversion figures; studio contact info, VAT settings.
- **Responsive UI:** designed from the refined 1672×941 desktop mockup; 390px and 1440px layouts reviewed via offline browser rendering.

## Local installation (Windows PowerShell)

```powershell
cd server
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:TEH_ADMIN_PASSWORD = "<your own strong password>"
$env:TEH_ADMIN_USERNAME = "owner"
$env:TEH_SEED_DEMO = "1"
$env:TEH_PUBLIC_INTAKE = "1"   # only to try the website form locally; closed by default
python -m uvicorn app:app --host 127.0.0.1 --port 4870
```

Open **http://127.0.0.1:4870/admin/** (the public site is at `/`) and sign in with `owner` and the password you chose.

The interface loads open-license Cormorant Garamond and Jost via Google Fonts, falling back to locally available fonts. For a privacy-sensitive production deployment, review and self-host suitable licensed font assets.

The bootstrap password is used only when the database is first created. It must be 12+ characters mixing upper and lower case, digits or symbols, or a 20+ character passphrase; example passwords from the documentation are refused. To change an existing password, run `python tools/reset_password.py` in this directory.

To start with **real empty records**, set `$env:TEH_SEED_DEMO = "0"` before the initial launch, or use a fresh database. Demo data is opt-in and visibly labelled **ILLUSTRATIVE DATA**. Do not use demo records for a production client account.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export TEH_ADMIN_PASSWORD='<your own strong password>'
export TEH_SEED_DEMO=1
python -m uvicorn app:app --host 127.0.0.1 --port 4870
```

The database defaults to `data/admin.sqlite3`; uploads to `data/uploads`. Both are excluded from Git.

Back them up with `python tools/backup.py` and check an archive with `python tools/restore.py <file> --verify-only`. Restore with the app stopped using `--force`; a safety backup is taken first. Backups contain customer data, so never commit them.

## Tests

```bash
pytest -q
node --check admin/assets/app.js
```

39 tests, every one on a throwaway database. Email always goes through a mocked provider, so tests never send real email.

| File | Covers |
|---|---|
| `test_app.py` | The original admin: login, CSRF, CRUD, money, quote revisions, PDFs, stock overlap, uploads. |
| `test_public.py` | Public intake: persistence, validation, idempotency, concurrency, origin/CORS, quarantine, rate limit. Also catalogue publish/rollback, quote from basket, and the migration. |
| `test_release_gates.py` | Release gates: fail-closed intake, owner alerts (not configured / sent once / failure + retry / spam / restart), made-to-order vs out-of-stock pieces, and no customer data or server files on the public surface. Also unknown-host refusal, spoof-resistant limits, login lockout, protected routes, CSRF/origin, Secure cookies, upload rejection, production startup refusal, password policy, restart persistence, and backup → restore → tamper refusal including the CLI tools and the staged restore. |

Browser acceptance: `node ../tools/e2e-acceptance.mjs` (see `../docs/07_ACCEPTANCE_BUILD.md`). All settings are listed in `.env.example`.

## Project structure

- `app.py`: FastAPI app, security headers, authenticated admin API, reporting, PDF generation, serves `/admin/` and the site
- `public.py`: public enquiry intake, live catalogue script, public media
- `catalogue.py`: catalogue publishing/rollback, enquiry detail, triage and quote drafts
- `common.py`: shared helpers, taxonomy (event types, services, categories), session/CSRF checks
- `notify.py`: owner alert for new enquiries (Resend HTTP API, standard library only)
- `runtime.py`: production gates, client address behind proxies, Secure cookies, storage check
- `backup.py`: consistent backups, verified and staged restores
- `db.py`: SQLite schema and additive migrations, password hashing, explicitly opt-in demo seed
- `seed/site-catalogue.json`: the website's built-in catalogue, for "Import site catalogue"
- `admin/index.html`, `admin/assets/`: login and admin shell, screens, styles and illustrative imagery
- `tests/`: API, security and integrity tests
- `docs/`: visual QA screenshots, approved reference and integration/limitations documentation
- `tools/reset_password.py`: owner password rotation · `tools/backup.py`, `tools/restore.py`: backups

## Important integration boundaries

**Not deployed.** The website's enquiry form and catalogue are connected to this service, but it runs only locally until hosting is approved; see `../docs/09_DEPLOYMENT_RENDER.md`. It is a standalone Python service, **not** a Cloudflare Worker. The "Website content" drafts are not wired into the site copy.

The only outgoing email is the owner's new-enquiry alert, and only once it is configured. There is no customer email, no payment processing, no user-management screen and no production deployment. Quotations are exported as PDF and marked sent by hand. Hosted video URLs are stored as references, not streamed or processed by the server.

Before real-client rollout, see `../docs/10_CLIENT_CHECKLIST.md` (materials and decisions) and `docs/INTEGRATION.md`.
