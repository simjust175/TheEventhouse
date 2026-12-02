# QA and completion boundaries — 18 Nov 2026

## Verified

- **8/8** automated FastAPI/SQLite tests pass locally.
- Authentication and CSRF; unauthorized requests return 401/403.
- Create/update/retrieve enquiry and linked contact.
- Quote maths: quantity, unit price, discounts, VAT, server-calculated CHF amounts; PDF begins with `%PDF`; revision history records old and new versions; unconfigured email send returns an explicit error.
- Rental held/confirmed stock blocks overlapping quantities; quoted stock does not; stock cannot be reduced below an active overlap; events with active reservations cannot be deleted.
- Save/publish content to the **content API only**, with explicit `public_site_connected:false`.
- Media upload, guarded deletion and HTTPS video reference.
- Public intake remains disabled by default.
- Visual and interaction **offline rendering** of the real HTML/CSS/JS (using backend-produced JSON) at 1672×941, 1440×900 and 390×844. The dashboard, all eleven navigation destinations, calendar grid, and five creation dialogs rendered without page JavaScript exceptions.

## Visual evidence files

- `reference-approved.png` — user-approved refined target.
- `overview-1672.png`, `overview-1440.png`, `overview-mobile.png` — current implementation.
- `enquiries-1672.png`, `quotes-1440.png`, `calendar-1672.png`, `inventory-1440.png`, `collections-1440.png`, `content-1440.png` — supporting screen samples.

## Limitations — do not claim production ready

- Managed Chromium in this execution environment blocks direct URL navigation to localhost. For layout QA, HTML/CSS/JS was rendered in an isolated browser document with mocked transport responses holding **real backend-generated JSON**. Thus visual evidence is an accurate implementation render, but **not a full end-to-end authenticated browser/network acceptance test**. API tests are separate. Re-run full real-browser Playwright on a developer machine before release.
- Approved screenshot is a generated visual reference, not editable design source. Photography is cropped from the approved user-provided concept; replace with client-licensed original images before production.
- Font rendering and photo crops can vary by platform; a final screenshot overlay with the exact production fonts is still required for pixel-level sign-off.
- Only owner login is implemented; no team invitations or roles editor.
- No external email, no live public enquiry connection, and no actual public-site content deployment. These are honest gated integrations, not fake success states.
- Media images currently use local persistent disk; videos are secure HTTPS links only. Cloudflare-native D1/R2 migration is pending.
- No user-session E2E test on real mobile Safari/Firefox yet; do not present it as complete.
