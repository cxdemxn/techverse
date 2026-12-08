# TechVerse ecosystem

Three separate responsive web products, backed by a shared Python WSGI API and SQLite database:

| Project directory | Local URL | Purpose |
| --- | --- | --- |
| `techverse-global/` | http://localhost:8000/techverse-global/ | Public ecosystem, resources, purchases, events, inquiries |
| `tg-housing/` | http://localhost:8000/tg-housing/ | Property discovery, requests, private tenant portal, housing/event administration |
| `tg-management/` | http://localhost:8000/tg-management/ | Private ledger, approvals, receipts, tasks, reports, audit history |

Each product has its own HTML entry point, application module, styles, manifest, icons, offline page, and scoped service worker. `shared/web/` contains reusable interface primitives; `shared/api/` is the controlled integration boundary. The clients never access the database directly.

## Run locally

Python 3.12+ is required. The core application uses the standard library; ReportLab is required for printable QR PDFs.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m shared.api.seed
.venv/bin/python -m shared.api.server --port 8000
```

For core workflows without installing optional packages:

```sh
python3 -m shared.api.seed
npm run dev
```

Open the URLs above. The app defaults to the public Global homepage. All apps use one local server and same-origin cookie authentication.

### Individual demo accounts

Seeding generates unique random passwords in **`shared/data/demo-credentials.json`**, with file permissions `0600`. This file is ignored by Git and is never served over HTTP. There is no shared or hard-coded password.

- `admin1@techverse.local` through `admin6@techverse.local`: six equal management administrators.
- `housing@techverse.local`: housing content and tenancy administrator.
- `events1@techverse.local` through `events5@techverse.local`: five event-only creators.
- `amara@example.test`, `kofi@example.test`: two isolated tenant accounts.
- `alex@example.test`: a resource customer.

New customers can register through either public app. Tenant status is granted only after staff approve onboarding. Find housing administration at `/tg-housing/#admin`; event creators use the same URL and see only their event workspace.

**Demo content is fictional.** Listings use original concept illustrations; resource downloads are explicitly labeled sample learning guides. Replace the catalog, files, dates, prices, and payment instructions before real use. Seeding does nothing if users already exist.

## Implemented workflows

- Global public pages, ecosystem/product status, services/training inquiries, community route, approved events, searchable resource catalog with department/level/category/price filters.
- Manual resource payment with evidence → central pending transaction → management review → receipt and backend-protected download entitlement. The price comes from the server, not the browser.
- Property discovery, verification/source labels, video links, room inventory, multi-property request baskets, staff request progression, private source agents and availability checks.
- Tenant portal with scoped tenancy, payment history, receipts, documents, acknowledgments, and notifications. QR PDF onboarding links preselect a property but do not grant tenancy access.
- Housing staff can add properties and agents, create rooms, update availability/room states, manage tenancy rent/due dates/termination, review onboarding, and issue tenant documents. Event creators can draft/submit only their own events; publication requires staff approval.
- Management ledger with income/expense records, evidence, review decisions, PDF receipts, linked adjustments, persistent discussions, and append-only audit records. Approved financial records cannot be edited or deleted even through ordinary SQL updates.
- Six equal administrators; multiple business entities; dashboard, cash-flow charts, business income breakdown, CSV reports, task planning with owners/dates/statuses, inquiries, catalog administration, and read-only ledger-derived insights.
- Daily idempotent reminder generator for 10, 5, 3, 0 and 1 day past due. In-app notifications work; SMS outbox entries explicitly remain `Unconfigured`.
- Per-product installable PWA manifests/icons and safe offline pages. Private APIs and financial records are never cached by service workers.

See [implementation status](docs/IMPLEMENTATION_STATUS.md) for limitations and remaining specification work. This is a working local MVP, not a completed production deployment.

## Verification

```sh
npm test
npm run check
# With the local server running and Playwright installed:
npm run test:e2e
```

The browser test uses `playwright` if locally installed. In this Codex environment it falls back to the bundled runtime; `PLAYWRIGHT_MODULE` can override that module path. Install Playwright separately on other machines: `npm install --no-save playwright`, then `npx playwright install chromium`.

Tests cover tenant isolation, creator permissions, immutable audit and approved financial records, CSRF, private files, resource entitlements, payment review idempotency, onboarding verification, reminder deduplication, reports, and app/PWA boundaries. Browser checks cover all three desktop apps, mobile navigation/layout, search, property baskets, tenant isolation, management sections, and event-only access.

## Operations

```sh
# Daily reminder scheduler (invoke via your deployment scheduler):
python3 -m shared.api.reminders
# Backup / restore verification (run from repository root):
python3 -m scripts.backup /secure/backups/techverse.tar.gz
python3 -m scripts.restore /secure/backups/techverse.tar.gz /new/empty/data-directory
# Provision real staff accounts on a fresh database, with interactive passwords:
python3 -m scripts.accounts create --email admin@example.com --name 'Admin name' --role management_admin
python3 -m scripts.accounts reset-password --email admin@example.com
```

The account tool caps management administrators at six and event creators at five. Provision six individual management accounts and five creators for a real deployment; never seed demo data into production. Password recovery currently requires an authorized operator; an email recovery flow is not implemented.

Use a dedicated persistent private data directory via `TECHVERSE_DATA_DIR`. Run production behind HTTPS with `ENVIRONMENT=production` and an exact `PUBLIC_ORIGIN`:

```sh
.venv/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --threads 4 shared.api.app:application
```

Set environment variables through the hosting platform; `.env` is not automatically loaded. `PUBLIC_ORIGIN` controls origin checks and printed QR URLs. Protect and rotate backups; test restoration. See [deployment notes](docs/DEPLOYMENT.md).
