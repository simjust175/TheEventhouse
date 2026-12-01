# The Event House — enquiry service and private admin

FastAPI + SQLite service that receives the website's enquiries, serves the static site from `../site`, and hosts the owner's private admin at `/admin/`. It was imported from the standalone admin prototype and extended for the client-acceptance release. See `../docs/07_ACCEPTANCE_BUILD.md` for the release overview, test results and launch gaps.

- **Public enquiry intake:** `POST /api/public/enquiries` with a signed form token, idempotency key, origin check, rate limit and spam quarantine. Each enquiry gets a reference (`EH-YYMM-XXXXX`) and its basket is stored line by line.
- **Catalogue publishing:** inventory items with website fields are published as numbered versions that the site loads from `/assets/js/catalogue.js`, with rollback.
- **Enquiry → quote:** the enquiry drawer shows availability on the event date and drafts a quotation from the basket.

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
$env:TEH_ADMIN_PASSWORD = "CHOOSE_YOUR_OWN_UNIQUE_12_PLUS_CHARACTER_PASSWORD"
$env:TEH_ADMIN_USERNAME = "owner"
$env:TEH_SEED_DEMO = "1"
python -m uvicorn app:app --host 127.0.0.1 --port 4870
```

Open **http://127.0.0.1:4870/admin/** (the public site is at `/`) and sign in with `owner` and the password you chose.

The interface loads open-license Cormorant Garamond and Jost via Google Fonts, falling back to locally available fonts. For a privacy-sensitive production deployment, review and self-host suitable licensed font assets.

The bootstrap password is used only when the database is first created. To change an existing password, run `python tools/reset_password.py` in this directory. The example string in these instructions is **not** a real password; replace it.

To start with **real empty records**, set `$env:TEH_SEED_DEMO = "0"` before the initial launch, or use a fresh database. Demo data is opt-in and visibly labelled **ILLUSTRATIVE DATA**. Do not use demo records for a production client account.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export TEH_ADMIN_PASSWORD='YOUR_OWN_LONG_UNIQUE_PASSWORD'
export TEH_SEED_DEMO=1
python -m uvicorn app:app --host 127.0.0.1 --port 4870
```

The database defaults to `data/admin.sqlite3`; uploads to `data/uploads`. Both are excluded from Git. Back these up before making changes to valuable client data.

## Tests

```bash
pytest -q
node --check admin/assets/app.js
```

21 tests: the original eight (login, CSRF, CRUD, financial calculations, quote revisions, PDFs, stock overlap, media uploads) plus thirteen for public intake (persistence, validation, idempotency and concurrency, origin/CORS, quarantine, rate limit, intake switch), catalogue publishing and serving, quote from basket with availability, and the database migration. Browser acceptance: `node ../tools/e2e-acceptance.mjs` (see `../docs/07_ACCEPTANCE_BUILD.md`). All settings are listed in `.env.example`.

## Project structure

- `app.py`: FastAPI app, security headers, authenticated admin API, reporting, PDF generation, serves `/admin/` and the site
- `public.py`: public enquiry intake, live catalogue script, public media
- `catalogue.py`: catalogue publishing/rollback, enquiry detail, triage and quote drafts
- `common.py`: shared helpers, taxonomy (event types, services, categories), session/CSRF checks
- `db.py`: SQLite schema and additive migrations, password hashing, explicitly opt-in demo seed
- `seed/site-catalogue.json`: the website's built-in catalogue, for "Import site catalogue"
- `admin/index.html`, `admin/assets/`: login and admin shell, screens, styles and illustrative imagery
- `tests/`: API, security and integrity tests
- `docs/`: visual QA screenshots, approved reference and integration/limitations documentation
- `tools/reset_password.py`: owner password rotation

## Important integration boundaries

**Not deployed.** The website's enquiry form and catalogue are now connected to this service, but it runs only locally until hosting is approved. It is a standalone Python service, **not** a Cloudflare Worker; deploying it on Cloudflare would require a Worker/D1/R2 port. The existing Cloudflare Pages site is untouched. The "Website content" drafts are not yet wired into the site copy.

There is **no real outgoing email service**, no payment processing, no user-management screen, and no production deployment. Sending a quotation through email is explicitly blocked, though PDF export and manual-sent tracking work. Hosted video URLs are stored as references, not streamed/processed by the server.

Before real-client rollout: confirm business copy/logo/media licenses; set secure production domain/HTTPS, database backups, anti-spam/CAPTCHA, rate limits, admin access policy, terms/privacy; verify staging recovery and backups. See `docs/INTEGRATION.md`.
