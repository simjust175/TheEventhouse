# Quality Lock review — 2 December 2026

The contract is the QUALITY LOCK comment on issue #2. This review covers branch `feat/client-acceptance-core`; the code was tested at commit `a67ad7e`.
Everything below was run **locally**, on fresh disposable databases. Nothing has been deployed, and no hosting cost has been incurred.

## 1. Changes made under the lock

Each change was classified before any code was touched. Each is one focused commit with a regression test.

| Change | Class | Failure case | Expected result | Evidence |
|---|---|---|---|---|
| Never assume VAT (`a44f45e`) | BUG, P0 (wrong price) | A studio that isn't VAT-registered would quote +8.1% VAT. | A new install has no VAT rate, and a quote can't be saved without one. At 0% the PDF has no VAT line. | `test_quotes_never_assume_vat…`; the browser run checks the empty-rate block and the 815.00 total; screenshot `qa/visual-pass1/desktop-admin-quote-form.jpg` |
| Blueprint deploys the PR branch; health reports the commit (`d9d7e66`) | CONTRACTED MUST-HAVE (§F, §E) | `render.yaml` pointed at `main`, which has no server, and runs couldn't name the commit they tested. | Staging deploys `feat/client-acceptance-core`, and `/api/health` returns `commit`. | `test_health_reports_the_deployed_commit`; `results.json` records `a67ad7e9b387` |
| Production requires a trusted-proxy setting (`a8de8ad`) | BUG, P1 (real IP checks) | With `TEH_TRUST_PROXY` unset behind Render, a forged `X-Forwarded-For` would dodge rate limits and the login lockout. | Production refuses to start without it. | `test_production_refuses_unsafe_configuration`; found by the rehearsal below |
| Seven-step acceptance run and ops drill (`e51e84b`, `a67ad7e`) | CONTRACTED MUST-HAVE (§C) | No single run proved the seven journeys against a named commit. | One command per environment, with PASS / FAIL / INCOMPLETE per step and the commit recorded. | `tools/e2e-acceptance.mjs`, `tools/ops-drill.mjs`; `qa/acceptance/results.json` |

No approved screen was redesigned, and no feature outside Release 1 was added.

## 2. The seven acceptance steps (local rehearsal, commit `a67ad7e`)

Run on a production-like local server: fresh database, default rate limits, allowed hosts set, and no trusted proxy because there is no proxy locally. The ops drill used two real process restarts on the same database. Result: **96 / 96 checks passed**.

| # | Step | Local result | What is still needed for PASS on staging |
|---|---|---|---|
| 1 | Customer browses | 8/8, INCOMPLETE | The client's real catalogue published. Locally only labelled preview placeholders exist, and on staging those fail by design. |
| 2 | Customer selects | **PASS** 11/11 | — |
| 3 | Customer submits | **PASS** 24/24 | Covers a double-click, a lost response with retry, network and server failures, and validation. |
| 4 | Owner receives | 22/22, INCOMPLETE | Resend configured, and one real alert to the studio inbox (checked by hand that it arrives exactly once). Spam hold, rate limit with forged headers, and the exact stored basket all pass already. |
| 5 | Owner quotes | 7/7, INCOMPLETE | The client's VAT status recorded in Settings. Locally the run proves the empty-rate block, then quotes at 0%. |
| 6 | Owner publishes | **PASS** 14/14 | Placeholder → incomplete → ready → publish → zero stock → made to order → rollback. |
| 7 | Operations survive | 10/10, INCOMPLETE | HTTPS, Secure cookie, production configuration and mounted disk can only be checked on Render. Protected admin, cookie flags, forged client address, unknown host, backup download, restart and restore all pass already. |

Staging procedure: `docs/09_DEPLOYMENT_RENDER.md` → *Staging acceptance run*.

## 3. Visual review

**Pass 1** covered desktop 1440 and mobile 390, both inspected by eye and audited by script:
- Pages: hero, collection, enquiry form, and the admin (login, dashboard, enquiries, enquiry drawer, quote form, inventory, quotes, settings).
- Measured: horizontal overflow, clipped text, small text and page errors.
- Compared against the approved baseline (`qa/compare/home-mobile_*.jpg`).
- Key frames are in `qa/visual-pass1/`.

- No horizontal overflow and no page errors on any page.
- "Clipped" elements were all intentional screen-reader text (`.sr-only`).
- Small text is the approved letter-spaced overlines, plus the deliberate dashed "TO CONFIRM" markers for missing client content.
- The mobile hero is a full-bleed photo with no headline or enquiry bar, the same as the approved baseline.

**Pass 2 (correction): no changes.** Pass 1 found no P0 or P1 visual defect, and the lock defers P2 polish. The approved hero, layouts, animations and CSS are untouched; no `site/` or `src/` file changed in this round.

## 4. Defect register

### P0 — launch blockers
| ID | Defect | Status |
|---|---|---|
| P0-1 | Quotes assumed 8.1% VAT | **Fixed** (`a44f45e`) |
| P0-2 | Privacy notice and consent wording not approved (form carries `draft-2026-12` and "PRIVACY WORDING TO CONFIRM") | **Open, client content.** Intake stays closed until approved. |
| P0-3 | Placeholder catalogue and photos are the only content | **Open, client content.** They are labelled as placeholders and can't be published as real stock. |
| P0-4 | Persistent storage and backups not verified on the real host | **Open, needs approval.** Rehearsed locally; the staging drill is ready. |

### P1 — blocks launch while the core workflow is affected
| ID | Defect | Status |
|---|---|---|
| P1-1 | Client address forgeable if `TEH_TRUST_PROXY` were unset in production | **Fixed** (`a8de8ad`) |
| P1-2 | No real enquiry alert yet (only "not sent" recorded) | **Open, needs approval.** Resend account and DNS. The admin list stays the monitored fallback, and the status is honest. |
| P1-3 | Business contact details empty, so quote PDFs and the footer show no contact | **Open, client content** (Settings plus footer copy). |

### P2 — after launch unless approved
| ID | Defect |
|---|---|
| P2-1 | Dashboard "New Enquiries" counts all enquiries in the last 30 days, while the sidebar badge counts status *new* (3 vs 2 in the test data). Label mismatch only. |
| P2-2 | On mobile, admin tables scroll sideways, so the readiness/status columns are off-screen until you swipe. |
| P2-3 | On mobile, long quote-line descriptions are cut off inside the input (the full text is kept). |
| P2-4 | The PDF header tagline is hard-coded ("… LIGHTING / TABLE SETTINGS") and doesn't use the approved service wording. |
| P2-5 | The motion suite's throttled 390 px frame-rate check depends on machine load (unchanged base behaves the same). Needs a real-phone check. |

**Open P0/P1 code defects: none.** The open P0/P1 items are client content and approvals, and are listed in `docs/10`.

## 5. Decision

**NO-GO for public launch. GO to provision staging once the deposit and Render cost are approved.**

Then run the staging acceptance twice: once on disposable data, and once after the client's catalogue, VAT status and alert setup. Launch only with 0 open P0/P1, all seven steps PASS on the staging commit, approved content and privacy wording, and the payment terms met (QUALITY LOCK §E).
