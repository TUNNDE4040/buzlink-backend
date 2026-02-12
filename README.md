# Buzlink Backend (FastAPI)

## 1. Backend Quickstart

1. Create and activate virtual environment:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create env file:

```bash
# Windows PowerShell:
Copy-Item .env.example .env
# macOS/Linux:
cp .env.example .env
```

Recommended presets:

```bash
# Local development preset
cp .env.local.example .env

# Production reference (do not commit real secrets)
cp .env.production.example .env.production
```

4. Ensure PostgreSQL database `buzlink` exists, then initialize tables:

```bash
alembic upgrade head
```

5. Run the API:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs`.
Use `/api/auth/token` in Swagger Authorize (OAuth2 password flow).

### Local Infra (API + Postgres + Redis)

Start full local stack:

```bash
docker compose -f docker-compose.dev.yml up -d
```

Tail API logs:

```bash
docker compose -f docker-compose.dev.yml logs -f api
```

Stop local stack:

```bash
docker compose -f docker-compose.dev.yml down
```

Run preflight checks before boot:

```bash
python scripts/preflight_check.py
```

Preflight for production env file:

```bash
python scripts/preflight_check.py --env-file .env.production --strict-warnings
```

CI/static production validation (skip network reachability checks):

```bash
python scripts/preflight_check.py --env-file .env.production.ci.example --strict-warnings --skip-connectivity
```

If Redis is unavailable locally, preflight reports a warning and continues because
auth rate-limiting/notifications have in-process fallback behavior.

## 2. Demo Data

Seed sample provider/customer accounts and sample records:

```bash
python scripts/seed_demo_data.py
```

Demo accounts:

- `provider@buzlink.dev` / `password123`
- `customer@buzlink.dev` / `password123`

## 3. Tests

Run core integration tests:

```bash
pytest
```

## CI

GitHub Actions workflow is in `.github/workflows/ci.yml`.
On each push/PR it will:

- install dependencies
- run `alembic upgrade head`
- run `pytest -q`

Deployed smoke checks are in `.github/workflows/smoke.yml`.
Set GitHub secret `DEPLOYED_BASE_URL` (example: `https://your-app.onrender.com`).
It validates:

- `/health`
- `/openapi.json`
- `/api/services`
- request ID header propagation
- runs every 30 minutes on schedule and opens a GitHub issue on scheduled failures

Deployed end-to-end flow checks are in `.github/workflows/e2e.yml`.
They validate:

- provider/customer register/login
- provider service creation
- customer booking creation
- provider booking acceptance

Manual Render deploy trigger is in `.github/workflows/deploy-render.yml`.
Set GitHub secret `RENDER_DEPLOY_HOOK_URL` (Render deploy hook endpoint).

Scheduled SLO checks are in `.github/workflows/slo-check.yml`.
Set GitHub secret `DEPLOYED_BASE_URL`.
It checks:

- error rate across deployed public endpoints
- p50 and p95 latency thresholds
- opens GitHub issue on scheduled SLO failures

Additional CI hardening in `.github/workflows/ci.yml`:

- production config preflight using `.env.production.ci.example`
- fresh Postgres migration check (`alembic downgrade base` then `alembic upgrade head`)

## Database Migrations

Create a migration after model changes:

```bash
alembic revision --autogenerate -m "describe change"
```

Apply migrations:

```bash
alembic upgrade head
```

Rollback one migration:

```bash
alembic downgrade -1
```

## 4. Minimal Frontend Client

A simple browser client is included in `frontend/`.

1. Keep backend running (`uvicorn app.main:app --reload`).
2. Serve frontend files:

```bash
cd frontend
python -m http.server 5500
```

3. Open `http://127.0.0.1:5500`.
4. Use API base `http://127.0.0.1:8000/api`.
5. Log in as a provider and click `Load Metrics` to view `/api/metrics/overview` KPIs.

## 4b. React Frontend Baseline

React scaffold is included in `frontend-react/`.

```bash
cd frontend-react
npm install
npm run dev
```

## 5. Production Deployment

### Render

- `render.yaml` is included.
- Set these required env vars in Render:
- `DATABASE_URL`
- `JWT_SECRET_KEY`
- Update `ALLOWED_ORIGINS` to your deployed frontend domain.
- Validate production config locally before deploy:
  - `python scripts/preflight_check.py --env-file .env.production --strict-warnings`

### Auth Load Check

Validate auth rate-limiter behavior under concurrent invalid auth attempts:

```bash
python scripts/load_auth_check.py --base-url http://127.0.0.1:8000 --requests 40 --concurrency 20
```

Expected result: both `/api/auth/login` and `/api/auth/token` should include at least one `429` response.

### Docker

Build and run:

```bash
docker build -t buzlink-backend .
docker run --env-file .env -p 8000:8000 buzlink-backend
```

## 6. Current Scope

- JWT authentication (`/api/auth/*`)
- User registration for `customer` and `provider`
- Service creation/listing (`electrician`, `plumber`)
- Booking request flow (`pending`, `accepted`, `rejected`)
- Lagos-only location validation
- Role-based access controls for booking/service actions
- Booking status transition guard (only pending can be updated)

## Query Options

`GET /api/services`

- `category` (optional)
- `location` (optional substring search, case-insensitive)
- `skip` (default `0`)
- `limit` (default `20`, max `100`)
- `sort_by` (`created_at`, `title`, `category`)
- `sort_order` (`asc`, `desc`)

`GET /api/bookings/mine`

- `status` (`pending`, `accepted`, `rejected`) optional
- `skip` (default `0`)
- `limit` (default `20`, max `100`)
- `sort_by` (`created_at`, `requested_date`, `status`)
- `sort_order` (`asc`, `desc`)

`GET /api/payments/mine`

- role-scoped list for authenticated `customer`/`provider`
- `status` (`pending`, `paid`, `failed`, `refunded`) optional
- `skip` (default `0`)
- `limit` (default `20`, max `100`)
- sorted by newest first (payment `id` descending)

## Auth Protection

Login lockout is configurable through:

- `MAX_LOGIN_ATTEMPTS` (default `5`)
- `LOGIN_LOCK_MINUTES` (default `15`)
- `AUTH_RATE_LIMIT_WINDOW_SECONDS` (default `60`)
- `AUTH_RATE_LIMIT_MAX_REQUESTS` (default `10`)
- `REDIS_URL` (optional, enables shared distributed rate limit)
- `AUTH_RATE_LIMIT_REDIS_PREFIX` (default `buzlink:auth_rate_limit`)

In `production`, `JWT_SECRET_KEY` must:

- be at least 32 characters
- not use default placeholder values

Applies to both:

- `POST /api/auth/login`
- `POST /api/auth/token`

Auth endpoints are also rate-limited per client IP and return `429` when exceeded.
If `REDIS_URL` is not set or Redis is unavailable, limiter falls back to in-memory mode.

## Request Tracing

Every response includes `X-Request-ID`.

- Send your own `X-Request-ID` header to trace a request across services.
- Error responses include a `request_id` field in JSON payloads.

## Email Notifications

Booking notifications are triggered for:

- booking created
- booking accepted/rejected

Configure SMTP using:

- `EMAIL_NOTIFICATIONS_ENABLED`
- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_FROM_EMAIL`
- `SMTP_USE_TLS`

If email is not configured, API behavior is unchanged and notifications are skipped.
Each delivery attempt is stored in the `notifications` table with status:
`pending`, `sent`, or `failed`.

Retry failed notifications:

- API (provider auth required): `POST /api/notifications/retry-failed`
- Script: `python scripts/retry_failed_notifications.py`
- Optional internal key header when configured:
  - `X-Internal-API-Key: <INTERNAL_API_KEY>`

When `ASYNC_TASKS_ENABLED=true`, notification dispatch is enqueued to Celery.
Run a worker:

```bash
celery -A app.core.celery_app.celery_app worker --loglevel=info
```

## Admin Moderation

Provider-only moderation endpoints:

- `GET /api/admin/users`
- `PATCH /api/admin/users/{user_id}/block?blocked=true|false`
- `GET /api/admin/services`

Blocked users cannot authenticate.
Admin moderation events are persisted in `audit_logs`.

## Payments and Disputes (MVP)

Monetization scaffolding endpoints:

- `POST /api/payments/initialize`
- `PATCH /api/payments/{payment_id}/status`
- `POST /api/payments/disputes`
- `PATCH /api/payments/disputes/{dispute_id}`

## Operations Playbook

Database backup (PostgreSQL):

```bash
pg_dump "$DATABASE_URL" > buzlink_backup.sql
```

Restore backup:

```bash
psql "$DATABASE_URL" < buzlink_backup.sql
```

Automated backup workflow: `.github/workflows/backup-db.yml`

- runs daily at 02:00 UTC (and manually)
- requires repository secret `DATABASE_URL`
- uploads SQL dump artifact retained for 7 days

Restore drill checklist:

1. Download latest backup artifact from GitHub Actions (`Backup DB` run).
2. Restore to a temporary database:
   - `createdb buzlink_restore_drill`
   - `psql "$DATABASE_URL_RESTORE_DRILL" < buzlink_backup.sql`
3. Run migrations and smoke check against restore target.
4. Document drill date, duration, and any failures.

Notification recovery:

- API: `POST /api/notifications/retry-failed`
- Script: `python scripts/retry_failed_notifications.py`

## Metrics

Provider-only overview endpoint:

- `GET /api/metrics/overview`
- `GET /api/metrics/trends?days=7`

Returns high-level counts and rates:

- users total/customers/providers
- total services
- bookings total/pending/accepted/rejected
- acceptance and rejection percentages

## Go-Live Checklist

- `python scripts/preflight_check.py --env-file .env.production --strict-warnings` passes
- `alembic upgrade head` executed on production database
- API health check passes: `GET /health`
- Celery worker running when `ASYNC_TASKS_ENABLED=true`
- SMTP values configured when `EMAIL_NOTIFICATIONS_ENABLED=true`
- `python scripts/smoke_test.py` passes against deployed base URL
- `python scripts/e2e_deploy_flow.py` passes against deployed base URL
