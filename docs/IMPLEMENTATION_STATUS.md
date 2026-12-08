# Specification implementation status

The supplied 13-page specification is the product baseline. Document recommendations about development agents, commits, and providers are not treated as additional user authorizations. This implementation uses the document’s Phase 1 priorities, plus selected later-phase workflows.

## Working now

| Specification area | Delivered |
| --- | --- |
| Three separated products | Three sibling directories; distinct routing, styles, manifests, offline pages; shared API and relational database |
| Public Global ecosystem | Home, about, services/training inquiry, products, community route, events, contact |
| Resources | Metadata, keyword/department/level/category/price filtering, preview text, payment submission, secure entitlement/download |
| Housing discovery | Categories, location/budget/status filters, private agents, verified/unconfirmed labels, video URL support |
| Request basket | Up to ten distinct properties, persisted request items, contact preference, staff progression, in-app notifications |
| Service apartments | Property-linked room inventory with server-validated states; occupied tenancies prevent marking a room available |
| Tenant portal | Authentication, scoped tenancies, payment history, receipt download, documents, acknowledgment, notifications |
| Onboarding | Property-specific printable QR PDF, request submission, staff verification and occupancy assignment |
| Payments | Manual evidence submission, server-authoritative resource price, pending ledger, named approval/rejection, immutable approved records, linked adjustment records |
| Receipts | Unique receipt IDs, PDF, approved source transaction linkage, authorized tenant/admin access |
| Events | Five initial creators, own-event drafts/submissions, staff publication/rejection, only approved public content |
| Management | Six equal admins, business dimensions, finances, housing overview, discussions, audit, tasks, CSV export |
| Notifications | In-app payment/request/onboarding/document messages; idempotent due-date reminder generator and logged SMS outbox |
| Analytical assistance | Deterministic read-only financial summaries citing source transaction IDs |
| Security foundation | scrypt hashes, opaque hashed sessions, expiry, HttpOnly/SameSite cookies, CSRF token/origin validation, login throttling, role/ownership enforcement, parameterized SQL, private file routes, security headers |
| Reliability | SQLite transactions and integrity constraints, repeat-approval protection, online backup and fresh-directory restore scripts |

## Not production-complete / outstanding scope

- **Payment provider:** No provider was specified or configured. Automated checkout is disabled; the webhook endpoint returns 503 and never marks a payment successful. Provider signature validation, event idempotency, refunds, settlement reconciliation, and provider integration tests must be implemented with the selected provider. The schema reserves provider event IDs.
- **External notifications:** Actual SMS, email, WhatsApp messaging, and web push are not connected. SMS reminder records remain `Unconfigured`, never falsely marked sent. The daily reminder command must be scheduled by deployment infrastructure.
- **Advanced housing administration:** No map/geocoding, uploaded property media library, agent commission accounting, booking calendar, photo profile editor, per-property request option outcomes UI, or automated rent renewal. Staff can create rooms, update due dates/rent, end tenancies, and release occupied units. Rent periods are recorded, but approval does not infer or advance a rent schedule; staff maintain the next due date.
- **Document/signature scope:** Text documents, private attachments, PDFs, and typed acknowledgment are supported. No certified e-signature provider or jurisdiction-specific legal validation. QR links preselect properties; property and per-unit printable QR codes are available.
- **Resource operations:** Catalog creation and protected PDF/image/ZIP downloads work. Structured preview files, catalog editing/versioning, refund revocation, support tickets, and complex entitlement expiry are not implemented. Seeded source-code/dataset cards deliver sample text learning guides, not production courseware.
- **Events/media:** Text metadata and registration links work. Flyer upload, recurring events, expiring homepage highlights, and full event field editing UI are outstanding.
- **Planning:** Tasks, statuses, owners, dates, and discussions work. Dedicated project grouping and task attachments are outstanding.
- **Reporting/AI:** Filtered CSV and interactive financial summaries work. Report PDFs, saved report snapshots, natural-language AI queries, and richer occupancy/overdue analytics are outstanding.
- **Authentication/abuse:** Operator password recovery exists; email-based recovery, email verification, MFA, and configurable identity providers are not implemented. Login throttling exists; deploy perimeter throttling for registration/contact/upload endpoints.
- **Scale:** Public lists load current records in one response; database pagination/index tuning and object-storage/CDN adapters are needed for large catalogs/media volumes. Local private file storage is appropriate for a single persistent host, not stateless multi-region deployments.
- **Production operations:** Hosting, TLS, scheduled backups/reminders, monitoring, upload malware scanning, provider credentials, real business details, privacy/legal notices, accessibility review, and disaster-recovery drills remain deployment work.

No cloud infrastructure was provisioned, no real payment was collected, no external message was sent, and no public deployment was performed.
