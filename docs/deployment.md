# Deployment and outage checklist

**Live pilot, 26 December 2026** · [Customer chat](https://dellivery-ndr-rescue-a0fm.onrender.com/) · [Readiness](https://dellivery-ndr-rescue-a0fm.onrender.com/health/ready) · [Operations](https://dellivery-ndr-rescue-a0fm.onrender.com/ops)

## Active free deployment

GitHub main feeds one Docker web service on Render Free in Singapore. Neon Free in the same region holds PostgreSQL data across service restarts. The HTTPS origin above is the base for both evaluator routes. Use synthetic records only.

1. Build the root Dockerfile from the reviewed revision. Select Free, keep one replica and use the image command. Render assigns PORT. A push to main can initiate a new build. Check the release workflow and deployed revision separately.
2. In Render's private environment set DATABASE_URL to the direct Neon PostgreSQL URI with TLS, DATA_KEY to a stable Fernet key, OPS_PASSWORD to a dedicated random password and TMS_API_KEY to the synthetic demo credential. Keep the grader key separate. Avoid simultaneous independent ledgers on one demo tenant.
3. Set MIGRATE_ON_START, SECURE_COOKIES, EVAL_ENABLED and JOBS_ENABLED to true. Omit PUBLIC_ORIGIN so the service reads RENDER_EXTERNAL_URL. For a different domain set the exact HTTPS origin without a trailing slash. Never upload a developer .env or set TEST_DATABASE_URL here.
4. [Startup](../app/serve.py) runs Alembic before Uvicorn. On migration failure it exits. Verify /health/live and /health/ready, then confirm that case counts increase and the desk can decrypt earlier records. Preserve DATA_KEY when changing revisions. Use backward-compatible migrations during overlapping releases.
5. Run the HTTPS checks below. Monitor instances, build minutes, bandwidth, database usage and failed deploys in the provider dashboards through 31 January 2027. Keep the URLs stable. No external keep-alive or paid failover is configured.

[Render Free](https://render.com/docs/free) sleeps after 15 minutes without inbound traffic. A cold request may take a minute. Intake, reminders and reconciliation pause during sleep. Once awake, the worker resumes from PostgreSQL. Job timing, availability through judging and remaining shared free quota cannot be guaranteed. Check [Neon plan limits](https://neon.com/docs/introduction/plans) as well. The always-on configuration below remains a production target.

### Verify from a clean client

From the checked-out project with dependencies installed, run the following in PowerShell.

```powershell
$origin = 'https://dellivery-ndr-rescue-a0fm.onrender.com'
uv run --frozen python scripts/live_check.py $origin
```

This checks health, pages, a static asset, login barriers and evaluator error responses. To test takeover on the synthetic tenant, append `--exercise` and enter the dedicated desk password at the hidden prompt. That mode consumes one future-delivery example, replays a draft and sends an approved reply. It does not confirm a shipment. Only enter a password after verifying the origin.

## Production target

```mermaid
flowchart LR
  Internet --> Edge[HTTPS and body limits]
  Edge --> Service[One always-on Linux service]
  Secrets[Host secret store] --> Service
  Service --> PG[(Managed PostgreSQL with backups)]
  Service -->|HTTPS| TMS[Sandbox]
  Release[Release migration] --> PG
```

1. Select an approved always-on host with outbound HTTPS, Python 3.12, uv, durable PostgreSQL and a stable TLS hostname. Use one non-sleeping instance. Record git rev-parse HEAD. Pin the revision. Build with `uv sync --frozen --no-dev --python 3.12`. Ship templates, static assets, migration files and lockfile. Exclude all private inputs.
2. Configure the variables in [CONTRIBUTING](../CONTRIBUTING.md). Use internal PostgreSQL with provider-required TLS and an application role with only the needed privileges. Set PUBLIC_ORIGIN to the exact HTTPS origin, SECURE_COOKIES, EVAL_ENABLED and JOBS_ENABLED to true. No grading keys or test flags. Create a dedicated operator credential in secrets. Keep DATA_KEY stable through replacement.
3. Back up before schema changes. Run `uv run --no-sync alembic upgrade head` once and `uv run --no-sync alembic check`. Start `uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-access-log` with the hosting platform's assigned port. Disable proxy and APM path/body logging, limit body size to 16 KiB, preserve Content-Length and Origin, configure trusted proxies and allow synchronous verification time.
4. Check GET /health/live and /health/ready. Verify scan progress by watching imported case count and newest event. A healthy schema alone cannot verify TMS service. Use incognito sessions for chat and operator. Check a new slot, reload, confirm once, inspect exact shipment and timeline, then check STOP on a separate shipment. Use a separate authorized sandbox key for the two evaluation routes. Recheck after a process replacement.
5. Monitor verification failures, unknown counts, stale leases, HTTP 429 and late first contacts. On repeated POST 500s keep evidence and restrict further write testing. In the desk open a review case and use Check TMS again once service recovers. If still unchanged leave it in review. Never treat a cached response as proof or use a new key to force a booking.
6. On release regressions pause ingress and the worker, capture a database backup and roll back only to a schema-compatible revision. Restore backups in isolation first. Reconcile prior external effects before enabling writes after a restore. Never reset production tables with pytest or run an unreviewed downgrade.

Before submission verify the actual signed-in deadline, required public links, evaluator credentials, retention window and walkthrough rules in the [participant portal](https://indiaaiopen.acciojob.com/aiopen/). The participant controls submission and the independent walkthrough. Do not publish live credentials in source control.

## Docker release path

Use the root Dockerfile on an approved always-on host. The image contains the application, locked runtime environment and migrations. It runs as UID 10001, listens on the host-provided PORT (default 8000) and uses the built-in readiness probe. Configure a separate PostgreSQL service and inject secrets at runtime. Do not copy the local database, private archive or .env into a build. The [Docker build guidance](https://docs.astral.sh/uv/guides/integration/docker/) and [PostgreSQL service reference](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers) describe the tools used in the workflow.

1. Build from the reviewed revision with `docker build --pull -t rescue:review .` or select Dockerfile build on the hosting service. Do not override the image entry command for normal serving.
2. Set DATABASE_URL, DATA_KEY, OPS_PASSWORD, TMS_API_KEY, PUBLIC_ORIGIN, SECURE_COOKIES=true, EVAL_ENABLED=true and JOBS_ENABLED=true in the host environment. The connection must be reachable from the container. Omit TEST_DATABASE_URL. No secret build arguments.
3. Before starting traffic, run `alembic upgrade head`, `alembic check` and `python -m app.preflight` on the image as release tasks with the same runtime variables. The Docker runtime does not include uv. The check consumes three successful TMS reads and local quota reservations without creating a TMS tenant or mutation. The --local switch is for local development only.
4. Configure one replica and disable sleeping. Allow up to 60 seconds for a synchronous call. Disable access and URL tracing including at the edge. By default the container ignores forwarded headers. Configure separate edge limits by client IP. Internal admission limits apply to the proxy address unless an operator configures a restricted trusted proxy list. Never trust arbitrary forwarded addresses.
5. Validate the hosted release using [Phase 7 release evidence](phase-7.md) and the [Phase 6 incident gates](phase-6.md). CI checks a local Linux container only. It does not publish an image, buy a plan, provision a database on your account or submit a project.
