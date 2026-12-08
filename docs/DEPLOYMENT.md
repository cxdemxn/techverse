# Deployment and recovery

1. Use separate data directories and secrets/configuration for local, staging, and production. Never run the demo seeder on a production database.
2. Install Python 3.12+, the requirements, and initialize the schema using `python -c 'from shared.api.database import init; init()'`. Provision real staff accounts with the operator tool. Require individual credentials.
3. Run Gunicorn behind a TLS reverse proxy. Bind the backend to a private/loopback interface. Export `ENVIRONMENT=production`, `PUBLIC_ORIGIN=https://your-domain.example`, and `TECHVERSE_DATA_DIR=/private/persistent/data`.
4. Route all three product prefixes, `/shared/web/`, and `/api/` to the application. Do not mount the repository root as an unrestricted static directory. Separate public domains require explicit session/origin architecture work; this implementation deliberately uses a single origin and three paths.
5. Keep the database, WAL files, uploaded files, and generated credential files outside public storage. Back up the database and private file directory together. The supplied online backup tool creates a consistent SQLite database snapshot; quiesce file uploads during a production snapshot if strict DB/file atomicity is required.
6. Apply reverse-proxy request limits and rate limits, malware scanning/quarantine for production uploads, request/error monitoring, dependency updates, and alerts. Never log request bodies, passwords, sessions, or private files.
7. Configure verified payment instructions, official support email, and official community URL. Select payment/SMS providers and implement/test their adapters before enabling them. Manual evidence remains subject to human bank/account verification.
8. Schedule `python -m shared.api.reminders` once daily in the business timezone. Monitor failures; a generated SMS outbox record does not imply delivery. Maintain tenancy due dates explicitly.
9. Schedule `python -m scripts.backup DESTINATION`. Encrypt backups at rest, restrict readers, and keep off-host copies with a business-approved retention policy. Run periodic restores into fresh staging directories using `python -m scripts.restore ARCHIVE NEW_DIRECTORY`.
10. Before launch, verify account roles with multiple users, payment/receipt round trips, downloads, mobile layouts, offline behavior, and backup restoration. Confirm the limitations in `IMPLEMENTATION_STATUS.md` against the intended launch scope.

## Rollback

Stop writes, retain a copy of the current database/files and application release, roll back the application to the previous compatible release, and rerun health/workflow checks. Do not blindly restore an older financial database: reconcile transactions written after the backup first. Schema upgrades must be versioned migrations before changing an existing production schema; the current `CREATE TABLE IF NOT EXISTS` initializer is a fresh-install foundation, not a general migration engine.

## Security boundary

Client-side navigation is never authorization. All private API routes enforce roles and/or ownership. Tenant documents/payments are scoped to the authenticated person. Housing admins do not receive management financial permissions. Event creators only manage their own event submissions. Audit logs and approved transactions are immutable under ordinary database updates, but database operators still control the host; off-host audit replication is needed for stronger tamper evidence.

The development server is for local evaluation only. SQLite is suitable for a single persistent host with modest write concurrency. Multiple application hosts need a transactional shared database and a shared private object store.
