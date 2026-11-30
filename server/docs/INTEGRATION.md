# Integration plan — The Event House Public Website ⇄ Admin

## Current project boundaries

**Public website:** `simjust175/TheEventhouse` (currently a static HTML/JS site prepared for Cloudflare Pages). Its homepage enquiry-bar GET form transfers occasion/date/guest selections to `enquiry.html`. The enquiry page is currently demo-only and transmits no data.

**Admin:** this **standalone** FastAPI + SQLite service. Existing public HTML, media, GSAP/Lenis animations, gallery and collections were not modified. Admin is not yet hosted publicly.

## 1. Enquiry intake

The server provides `POST /api/public/enquiries`, **disabled by default** (`TEH_PUBLIC_INTAKE=0`). It has strict origin matching, an optional honeypot and field validation, but **production requires** bot protection, abuse-rate limiting, proper consent/privacy text and confirmed allowed origins before enabling it.

Target field mapping:

| Public site field | Admin field |
| --- | --- |
| `type` | `event_type` |
| `date` | `event_date` |
| `guests` | `guest_range` |
| Name/email/phone | `name`, `email`, `phone` |
| Services selections | `services_json` |
| Town/venue | `location` |
| Freeform message | `message` |

The authenticated admin then shows incoming enquiries, and can prepare a quote. Do not claim that the public site is connected until a staging form submission is visible in the database.

## 2. Quote → event → inventory

Quotes store normalized line items and immutable snapshots in `quote_revisions`. CHF is held as integer cents; VAT in basis points. A client accepting a quote does **not** automatically reserve stock.

A reservation explicitly distinguishes `requested`, `quoted`, `held`, `confirmed`, `cancelled`. Only held/confirmed quantities block availability. Check is transactional (`BEGIN IMMEDIATE`) and takes all overlapping date ranges into account. Do not reimplement availability checks solely in browser JavaScript.

## 3. Website content editor

`PATCH /api/content/{key}` saves an admin draft; `POST /api/content/{key}/publish` publishes it **to the admin content API only**. `GET /api/public/content` exposes the published section JSON. The site currently does not consume this endpoint.

Future integration: public frontend (or a build-time content generator) reads approved published JSON for copy, gallery and hero media; preserve the existing HTML shell, typography and GSAP animations. Preview on staging first, then promote reviewed content; do not expose a raw HTML field that could break the layout. Plan a fallback when the content service is unavailable.

## 4. Media storage and deployment

Images currently save under `data/uploads` on the FastAPI host. For long-term Cloudflare-native infrastructure, migrate to R2 for objects and D1 for records; authenticate admin APIs using a supported identity provider or carefully implemented password/session model. This is a **future engineering step** and no Cloudflare account secrets are needed or stored by this package.

For a short-lived private demo, the Python app can run on a suitable host with a persistent disk, HTTPS and restricted access. Do not place SQLite on ephemeral storage. Do not set `TEH_SEED_DEMO=1` on a client account.

## 5. Deployment gates

1. Client-approved visual dashboard and workflow.
2. Separate backend staging hostname and owner login, HTTPS, authenticated endpoints.
3. Persistent DB/uploads and documented backup/restore test.
4. Real public enquiry submission with anti-spam and client consent language.
5. Quote export and actual client confirmation workflow tested.
6. Content preview/review/publish adapter tested on the existing public website.
7. Rental double-booking race test using concurrent requests on the chosen production database.
8. Private-production rollout only after owner acceptance.
