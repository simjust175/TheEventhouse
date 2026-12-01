# Partner referrals: architecture and data boundaries (not built)

Status: **design only.** This builds on the product proposal in `06_PARTNER_REFERRALS_MVP.md`.
Nothing in this release routes, emails or stores anything for partners. This note
describes where Phase 1B would attach, so the core release does not have to change
when (and if) it is approved.

## What is already in place

| Element | Where | Purpose for a future Phase 1B |
|---|---|---|
| `inventory.fulfilment_type`, `enquiry_items.fulfilment_type` | `server/db.py` (v2 migration), default `'in_house'` | Marks which pieces and services a partner would fulfil. Copied onto each requested item at submission. The admin and API cannot set it today, so everything is `'in_house'`. |
| `enquiry_items` | one row per requested piece, snapshot of name, category and quantity | Lets each partner later receive only their own items, without re-reading the customer's basket. |
| Immutable enquiry + idempotency key | `enquiries.reference`, `idempotency_key`, `payload_hash` | A future referral fan-out can be keyed off one stored parent, so retries never duplicate partner requests. |
| Consent + privacy version | `enquiries.consent_at`, `privacy_version` | Proves which wording the customer accepted. Partner sharing needs wording that names this use. |
| Server secret | `settings.secret_key` / `TEH_SECRET_KEY` | Already signs form tokens. The same mechanism can sign single-purpose partner links. |

## Proposed additions (only after approval)

```
partners            id, name, categories_json, inbox_email, commission_pct, active,
                    terms_version, notes, created_at
inventory           + partner_id NULL → partners.id  (fulfilment_type = 'partner')
partner_referrals   id, enquiry_id, partner_id, status, token_hash, token_expires_at,
                    booked_value_chf, booked_at, commission_pct_snapshot,
                    commission_due_chf, settled_at, created_at, updated_at
                    UNIQUE (enquiry_id, partner_id)          -- one per partner per enquiry
partner_referral_items   referral_id, enquiry_item_id        -- the partner's slice only
outbound_messages   id, kind, referral_id, status, provider_id, error, attempts, created_at
```

## Boundaries

- **Public site:** may say "fulfilled by a trusted partner". It never shows partner names, commission or contact details without approval. There is no checkout and no "order confirmed".
- **Customer data to a partner:** only that partner's items, the event date and place, and the contact fields the customer agreed to share. Never other partners' items, internal notes, quarantine flags or commission.
- **Partner links:** signed, single purpose (acknowledge / report outcome), expiring, rate-limited, and stored as a hash. A forged or expired token returns a generic refusal.
- **Commission:** calculated only from a reported booked value under the partner's snapshot rate. It is never triggered by a submission. Cancellations zero it.
- **Email:** an `outbound_messages` row is written before sending. Delivery status is visible in the admin, failures can be retried, and nothing is ever shown as sent when it was not.
- **Code:** a separate `server/partners.py` router behind a `TEH_PARTNERS=1` feature flag, plus its own migration (`user_version` 3). The public intake path stays unchanged. Fan-out runs after the enquiry is committed.

## Acceptance criteria

These are the Phase 1B tests in `06_PARTNER_REFERRALS_MVP.md`, plus one more: with
`TEH_PARTNERS` unset, the schema, API and every existing test behave exactly as in this release.
