# The Event House — Private Admin (independent build)

A separate, working admin application developed against the **approved refined dashboard mockup**. This does **not** alter or deploy over The Event House's existing public website.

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
cd the-event-house-admin
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:TEH_ADMIN_PASSWORD = "CHOOSE_YOUR_OWN_UNIQUE_12_PLUS_CHARACTER_PASSWORD"
$env:TEH_ADMIN_USERNAME = "owner"
$env:TEH_SEED_DEMO = "1"
python -m uvicorn server:app --host 127.0.0.1 --port 4870
```

Open **http://127.0.0.1:4870/** and sign in with `owner` and the password you chose.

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
python -m uvicorn server:app --host 127.0.0.1 --port 4870
```

The database defaults to `data/admin.sqlite3`; uploads to `data/uploads`. Both are excluded from Git. Back these up before making changes to valuable client data.

## Tests

```bash
pytest -q
node --check static/assets/app.js
```

Eight API/integrity tests cover login, CSRF, persistent CRUD, financial calculations, quote revision history, PDFs, stock overlap and reduction, media uploads, and gated public intake. See `docs/QA_RESULTS.md`.

## Project structure

- `server.py`: FastAPI API, authenticated operations, reporting, PDF generation
- `db.py`: SQLite schema, password hashing, explicitly opt-in demo seed
- `static/index.html`: login and admin shell
- `static/assets/app.js`: fully interactive dashboard and screen modules
- `static/assets/style.css`: visual design system, responsive layout
- `static/assets/*.webp`: licensed/approved-screen-derived illustrative imagery
- `tests/test_app.py`: acceptance/integrity tests
- `docs/`: visual QA screenshots, approved reference and integration/limitations documentation
- `tools/reset_password.py`: owner password rotation

## Important integration boundaries

**Not yet connected to the live public website.** The public site currently has a frontend-only enquiry form, and this new admin's content publication endpoint is separate. Those two systems must be integrated in a controlled release. The admin currently runs as a standalone Python service, **not** as a Cloudflare Worker; deploying it fully on Cloudflare requires a Worker/D1/R2 port. The existing Cloudflare Pages site is untouched.

There is **no real outgoing email service**, no payment processing, no user-management screen, and no production deployment. Sending a quotation through email is explicitly blocked, though PDF export and manual-sent tracking work. Hosted video URLs are stored as references, not streamed/processed by the server.

Before real-client rollout: confirm business copy/logo/media licenses; set secure production domain/HTTPS, database backups, anti-spam/CAPTCHA, rate limits, admin access policy, terms/privacy; complete enquiry and publishing integrations and verify independent staging recovery. See `docs/INTEGRATION.md`.
