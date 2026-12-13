# Next Phase Plan: PWA, Backup, and Subscription

Status: plan only. No PWA, backup, or billing code is included in this phase.

## Current Baseline

- React/Vite frontend and FastAPI/SQLAlchemy backend.
- SQLite is the local/demo database. PostgreSQL is supported by the schema and
  Alembic migrations and is intended for Docker/production deployments.
- Companies, users, parties, LRs, status history, and audit logs are already
  scoped by `company_id`. This is a useful base for per-company plans, but the
  application is not yet a self-service multi-tenant SaaS.
- LR numbers are generated server-side from `company.next_lr_sequence`.
- Audit logs are append-only through the API; there is no audit mutation route.
- Backups are currently an operator responsibility. There is no scheduled job,
  off-site copy, restore UI, or retention policy.

## Phase 1: Installable PWA

### Goal

Make the app installable on Android/iOS/desktop and keep the app shell usable
on weak or intermittent networks without risking LR data integrity.

### Recommended Scope

1. Add a web app manifest with name, short name, icons, theme/background colors,
   display mode, start URL, and scope.
2. Add a service worker using Workbox or Vite PWA tooling.
3. Cache the app shell and static assets with a versioned cache.
4. Use network-first behavior for API GETs with a short timeout/fallback where
   safe. Do not cache authenticated API responses in shared caches.
5. Show a clear offline banner and disable actions that require the server.
6. Keep LR creation, finalization, status changes, party edits, and exports
   online-only in the first release. This avoids offline LR-number conflicts,
   duplicate finalization, and stale audit records.
7. Add an update prompt when a new service worker is ready, so users do not
   remain on an old frontend indefinitely.

### Stretch Scope, Only After Server Idempotency Exists

- Queue draft LR creation offline with a client-generated idempotency key.
- Replay queued writes on reconnect and show a conflict/review screen.
- Never queue finalization or status history writes without an explicit
  conflict-resolution design.
- Do not store JWTs or sensitive party data in long-lived cache entries.

### Acceptance Criteria

- Lighthouse PWA installability checks pass.
- App shell opens after the first successful visit while offline.
- Online-only actions show a clear message and do not silently fail offline.
- Auth expiry and server errors are distinguishable from offline state.
- A service-worker update does not lose an in-progress LR form.
- Existing frontend typecheck/build and Playwright smoke tests still pass.

### Open Questions

- Is offline read-only acceptable for the first release, or is offline draft
  creation a launch requirement?
- Which devices/browsers must be supported (Android Chrome, iOS Safari,
  desktop Chrome/Edge/Firefox)?
- Should install prompts be custom-branded or left to the browser?
- What is the minimum network condition for “usable” (2G, intermittent 3G)?
- Who owns app icons and brand assets?

## Phase 2: Server-Side Backup and Restore

### Goal

Provide recoverable, tested backups without exposing database credentials or
requiring the operator to remember manual commands.

### Recommended Design

1. Add a scheduled backup job outside the request process:
   - SQLite: use the SQLite backup API or `VACUUM INTO` for a consistent copy.
   - PostgreSQL: use `pg_dump` in custom format with a separate backup role.
2. Write backups to a local staging directory, then upload off-site to
   S3-compatible object storage.
3. Encrypt backups at rest and in transit. Use a dedicated backup bucket and
   least-privilege credentials; never reuse the application database password.
4. Record each backup in a small metadata table or manifest: timestamp, size,
   checksum, database revision, storage key, status, and error.
5. Retain daily backups for a defined window and monthly backups for a longer
   window. Define deletion and legal-hold behavior before deleting anything.
6. Add a restore runbook and an automated restore drill into a disposable
   database. A backup is not considered valid until a restore test succeeds.
7. Expose backup status to administrators, but do not expose download URLs or
   storage credentials in the browser.
8. Alert on failed backups, missing uploads, checksum mismatches, and expired
   retention.

### Suggested Data and API Shape

- `backup_runs`: `id`, `company_id` (nullable for global), `started_at`,
  `finished_at`, `status`, `size_bytes`, `checksum`, `storage_key`,
  `database_revision`, `error`.
- Admin-only endpoint: `GET /api/admin/backups` returning redacted status.
- Optional admin endpoint to request a manual backup, rate-limited and audited.
- Restore is an operator/CLI workflow first, not a browser action.

### Acceptance Criteria

- A scheduled backup runs and uploads successfully with a recorded checksum.
- A restore drill recreates a database at the expected Alembic revision.
- A failed upload or checksum mismatch produces an alert and non-success status.
- Backup credentials are not present in logs or API responses.
- Backup and restore procedures are covered by tests or scripted drills.
- Retention deletion only removes backups that are older than policy and are
  not the last known-good copy.

### Open Questions

- Is the deployment SQLite-only, PostgreSQL-only, or both?
- Which storage provider is approved (AWS S3, Cloudflare R2, MinIO, other)?
- What recovery-point objective (RPO) and recovery-time objective (RTO) are
  required? Daily is not sufficient for a busy transport office if an
  intraday outage is unacceptable.
- Who is allowed to trigger a manual backup or request a restore?
- What retention period and legal requirements apply to LR and invoice data?
- Are backups per company or per whole database in a future multi-tenant model?

## Phase 3: Subscription and Trial Plan

### Goal

Support a paid SaaS or managed-hosting offer with a clear trial, per-company
limits, and an auditable subscription lifecycle. Do not build billing until the
commercial model is agreed.

### Recommended Model

1. Keep plans at company level. Add a `subscription` or `company_billing`
   record with plan code, status, trial start/end, current period, seat limit,
   LR quota, and provider customer/subscription IDs.
2. Start with manual/offline payment support and admin overrides before adding a
   payment gateway. This lets the team validate pricing and operations.
3. If a gateway is added, use hosted checkout and webhooks. Verify webhook
   signatures, make handling idempotent, and never trust client-reported
   payment state.
4. Define feature gates centrally on the backend. Frontend checks are only UX;
   API authorization must enforce limits.
5. Trial rules should be explicit:
   - Trial length and start event (company creation vs first login).
   - Whether trial users can export CSV/PDF and create unlimited LRs.
   - What happens at expiry: read-only, limited write, or lockout.
   - How data is retained and exported after expiry.
6. Add an audit event for trial start, plan change, payment success/failure,
   grace period, cancellation, and admin override.
7. Add graceful degradation and clear billing UI. Never delete customer data
   automatically on failed payment without a documented retention policy.
8. Account for Indian GST invoicing, place of supply, currency, and whether the
   seller is the software vendor or a reseller.

### Minimum Data Shape

- `company_subscriptions`: `company_id`, `plan_code`, `status`, `trial_ends_at`,
  `current_period_start`, `current_period_end`, `seat_limit`, `lr_quota`,
  `provider`, `provider_customer_id`, `provider_subscription_id`,
  `cancel_at_period_end`, `created_at`, `updated_at`.
- `billing_events`: provider event id, event type, payload hash, processed_at,
  result, so webhook retries are safe.
- Optional `plan_limits` reference table for plan metadata.

### Entitlement Rules to Decide

- Seat limit: active users or all users?
- LR quota: finalized LRs, drafts, or both? Which date defines the period?
- Overage: block creation, charge extra, or allow with warning?
- Downgrade: what happens to data above the lower limit?
- Grace period length and read-only behavior.
- Super-admin bypass and how it is audited.

### Acceptance Criteria

- Trial start/end is visible to the company admin and enforced by the API.
- Limits are enforced server-side and return actionable error messages.
- Webhook retries cannot create duplicate invoices or extend a subscription
  twice.
- Plan changes and payment failures are audited and visible to support.
- Expired accounts retain data and have a documented read/export path.
- Billing secrets are never logged or returned to the browser.

### Open Questions

- Is this a single-company on-premise product, a hosted multi-tenant SaaS, or
  both?
- Who is the legal seller and what GST/invoice details are required?
- Which payment provider and currencies are approved?
- What are the plan names, prices, seat limits, LR quotas, and trial length?
- Should a trial require a card? Should there be a manual sales-assisted trial?
- What happens to data after cancellation and after the retention window?
- Is usage metered by LR count, users, branches, storage, or a combination?
- Who can issue refunds, credits, and manual overrides?
- Are there support/SLA commitments tied to a plan?

## Delivery Order and Dependencies

1. PWA manifest, app-shell caching, offline banner, and update flow.
2. Backup job, metadata, off-site upload, alerts, and a tested restore drill.
3. Billing data model, backend entitlement checks, admin overrides, and audit
   events.
4. Optional payment gateway and webhook processing only after pricing and legal
   requirements are settled.
5. Optional offline draft writes only after server-side idempotency and conflict
   handling are designed and tested.

## Tests and Evidence Required

- PWA install/update/offline smoke tests at desktop and mobile viewports.
- Backup checksum, restore-to-disposable-DB drill, and failed-upload alert test.
- Entitlement tests for trial, active, grace, expired, cancelled, and over-limit
  states.
- Webhook replay/idempotency tests if a gateway is added.
- Audit assertions for trial, plan, payment, and admin override events.
- Documentation for operator restore, billing support, and incident response.
