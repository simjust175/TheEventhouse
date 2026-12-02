# Integration: public website ⇄ enquiry service ⇄ owner admin

Current state as of the client-acceptance release (December 2026). The release overview and test results are in
`../../docs/07_ACCEPTANCE_BUILD.md`; hosting is covered in `../../docs/09_DEPLOYMENT_RENDER.md`.

## 1. One service, one origin

This FastAPI app serves the static website (`../site`), the public API (`/api/public/...`) and the owner admin
(`/admin/`). The enquiry form posts to the same origin. A separately hosted static site would need `TEH_API.base`
(`site/assets/js/config/api.js`) and `TEH_PUBLIC_ORIGINS` to be set.

## 2. Enquiry intake (connected)

`POST /api/public/enquiries` is **closed unless `TEH_PUBLIC_INTAKE=1`** (fail closed). When open, each request needs:

- a signed form token,
- a same-origin `Origin` header,
- an `Idempotency-Key`,
- and must pass validation and the per-client rate limits.

Suspected spam is quarantined, not discarded. The website maps fields as follows:

| Website field | Stored as |
|---|---|
| `type` (wedding/private/corporate/other, also accepted from the homepage GET link) | `event_type` |
| `occasion` (optional, more specific) | `occasion` |
| `date`, `guests`, `place` | `event_date`, `guest_range`, `location` |
| `name`, `email`, `phone` | `name`, `email`, `phone` (+ linked contact) |
| `services[]` | `services_json` (labels) |
| `lang`, `message` | `language`, `message` |
| `consent`, `privacy_version` | `consent_at`, `privacy_version` |
| basket `items[]` (`id`, `qty`) | `enquiry_items` rows, linked to inventory by website ID |

Each saved, non-quarantined enquiry gets one owner-alert record (`notifications`). The alert is emailed only when
Resend is configured, and its real outcome is stored.

## 3. Catalogue (connected)

Inventory items carry their website fields. **Publish** stores an immutable version, and the site loads it from
`/assets/js/catalogue.js`.

- Placeholder and incomplete items (no photo, description, category or website ID; rental pieces also need stock and a price) are never published.
- The live catalogue is re-filtered against current stock on every request. Rental pieces at zero stock are withdrawn; made-to-order and partner pieces (`made_to_order`, `fulfilment_type='partner'`) are never hidden or capped by stock.
- With nothing published, the site shows its built-in preview listings, labelled as placeholders.

## 4. Quote → event → inventory

- Quotes store normalised line items, with immutable snapshots in `quote_revisions`.
- CHF amounts are held as integer cents, and VAT in basis points.
- "Prepare quote" drafts lines from the enquiry basket at inventory prices, showing availability on the event date.
- Accepting a quote does **not** reserve stock. Reservations are `requested`, `quoted`, `held`, `confirmed` or `cancelled`, and only held or confirmed quantities block availability. The check is transactional (`BEGIN IMMEDIATE`).

## 5. Website content editor (not connected)

`PATCH /api/content/{key}` and `POST /api/content/{key}/publish` save and publish section JSON to the content API
only. **The public pages don't read it**, so website text is changed in `src/pages` and rebuilt. Connecting
it is a future step, not a launch blocker.

## 6. Media

- Uploads go to `TEH_UPLOADS` (on the persistent disk in production).
- Only JPG, PNG and WebP under 8 MB pass, verified with Pillow and stored under random names.
- Website copies are WebP, and are served publicly only while they are referenced by the live catalogue.

## 7. Timeouts, retries and error paths

| Step | Limit | On failure |
|---|---|---|
| Browser → `POST /api/public/enquiries` | 20 s (`AbortController`), body ≤ 64 KB | The form says the enquiry may not have been sent and keeps the basket and every field. The same `Idempotency-Key` is reused on the next press, so a request that did arrive is never stored twice. |
| Expired form token / key conflict | one automatic refresh | A second failure is shown to the visitor; nothing is stored. |
| Intake closed (`TEH_PUBLIC_INTAKE` not `1`) | — | 503 with `code: intake_disabled`; the form says enquiries are temporarily unavailable. |
| SQLite write | `busy_timeout` 10 s, connection timeout 20 s | 500; the browser shows "not sent" and keeps the input. The enquiry, its basket and its alert record are one transaction. |
| Owner alert → Resend | 10 s, provider idempotency key per enquiry | Recorded as `failed` with the error; the owner can retry from the enquiry. Alerts left pending by a restart (last 2 days) are resumed at startup. Never reported as sent unless the provider accepted it. |
| Unknown `Host` header | — | 400 `Unknown host` (except `/api/health`). |

## 8. Remaining deployment gates

See the go-live steps in `docs/09_DEPLOYMENT_RENDER.md` and the client materials in `docs/10_CLIENT_CHECKLIST.md`.
