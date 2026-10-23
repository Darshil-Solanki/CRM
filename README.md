# CRM

[![CI](https://github.com/Darshil-Solanki/CRM/actions/workflows/ci.yml/badge.svg)](https://github.com/Darshil-Solanki/CRM/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.14-blue)
![Django](https://img.shields.io/badge/django-6.1-green)
![React](https://img.shields.io/badge/react-19-61dafb)

A multi-tenant customer relationship manager. Django and Django REST Framework serve a JWT API, live order updates over WebSockets, background email with Celery, and a React + TypeScript single-page app for the daily work.


## Highlights

- **Multi-tenant by design:** every record belongs to an organization, and the same access rules protect the API and the live feed.
- **Role-based access:** managers see their whole organization, and sales reps see only the customers they own.
- **Sales workflow:** searchable customers, products and orders, an order pipeline filtered by date (drag and drop, a status dropdown on each card, and keyboard moves), a per-customer timeline of notes, calls, tasks and emails (with templates), file attachments and change history.
- **Analytics:** booked and delivered revenue, conversion rate, monthly revenue, top customers and a rep leaderboard, cached per organization and invalidated on every change.
- **Live updates:** order changes reach every open browser within a second of committing, and the pipeline, dashboard and analytics refresh themselves.
- **Audit trail:** every change to customers, orders and products is recorded with its author.
- **Engineering:** typed frontend, 98% test coverage with an 85% gate, OpenAPI docs, and CI for lint, tests and security scans.

## Architecture

```mermaid
flowchart LR
    Browser["Browser<br/>React SPA at /app/"] -- "HTTPS + JWT" --> Web
    Browser -- "WebSocket /ws/orders/" --> Web
    Web["Daphne (ASGI)<br/>Django + DRF + Channels"] --> DB[(SQLite or PostgreSQL)]
    Web --> Redis[(Redis)]
    Worker["Celery worker"] --> Redis
    Worker --> DB
    Worker -- "SMTP" --> Mail["Email provider"]
```

- **Web process:** Daphne serves HTTP and WebSockets. It also serves the built React app under `/app/`.
- **Data:** SQLite by default, PostgreSQL when `POSTGRES_DB` is set.
- **Redis:** the Celery broker, the shared cache and the WebSocket channel layer.
- **Worker:** sends email in the background and logs each sent email on the customer's timeline.

## Quick start (local)

Requires Python 3.14 and Node 24 for the frontend.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env                   # optional: the defaults already run in development mode
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo --password demo-pass-123   # optional sample data
python manage.py runserver             # API and admin at http://127.0.0.1:8000/
```

The demo data creates an organization with a manager, two sales reps and an admin, all named `demo_*` and using the password you pass. `seed_demo` only creates its own accounts. It never changes an existing user's password, role or organization.

Build the frontend to use the React app at http://127.0.0.1:8000/app/ (`/` redirects there):

```bash
cd frontend && npm ci && npm run build && cd ..
```

For frontend development with hot reload, run `npm run dev` in `frontend/` and open http://localhost:5173/app/. Vite forwards `/api` and the `/ws` live feed to the Django server on port 8000.

Sending an email from a customer page only queues it; a Celery worker sends it and prints it (console backend) in the worker's terminal. Either run `celery -A crm worker -l info` with Redis running, or start the server with `CELERY_EAGER=1 python manage.py runserver` to send emails inline, printed in the server's terminal.

## Configuration

Settings are read from environment variables and from a `.env` file in the project root (loaded with python-dotenv). Real environment variables take precedence over `.env`. `.env.example` lists every variable; copy it to `.env`. Without any configuration the app runs in development mode. Production must turn debug off with `DJANGO_DEBUG=0`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_ENV_FILE` | `.env` in the project root | Path of the env file to read, e.g. `/basedir/crm.env`. |
| `DJANGO_DEBUG` | `1` | `0` for production. Debug mode allows a built-in dev secret key and prints email to the console. |
| `DJANGO_SECRET_KEY` | required when debug is off | Signs sessions, CSRF tokens and JWTs. Use a long random value. |
| `DJANGO_ALLOWED_HOSTS` | empty | Comma-separated host names, e.g. `domain.com`. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | empty | Comma-separated origins, e.g. `https://domain.com`. |
| `DJANGO_HTTPS` | `1` when debug is off | Enables HTTPS redirects, HSTS and secure cookies. Set `0` for plain-http local runs. |
| `POSTGRES_DB` | unset (SQLite) | Setting this switches to PostgreSQL. Also set `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`. |
| `REDIS_URL` | unset | Shared cache and WebSocket channel layer. Without it, each process keeps its own. |
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` | Where Celery sends background jobs. |
| `CELERY_EAGER` | `0` | `1` runs Celery tasks inline. Useful when no broker is running. |
| `EMAIL_BACKEND` | console (debug) / SMTP | Set `django.core.mail.backends.smtp.EmailBackend` in production. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` | — | SMTP settings. |
| `DEFAULT_FROM_EMAIL` | `CRM <noreply@domain.com>` | Sender address for outgoing email. |

Attachment limits (`ATTACHMENT_MAX_BYTES`, `ATTACHMENT_EXTENSIONS`) and JWT lifetimes are in `crm/settings.py`.

## Users, roles and organizations

- **Organizations:** users belong to one organization through a `Membership`, set in `/admin/` (under Organizations or Memberships). The app shows the organization next to the user's name. Users never see another organization's records. A user without a membership sees nothing, cannot create records, and is told to ask an administrator.
- **Admin:** a superuser. Sees everything in their organization and manages accounts in `/admin/`.
- **Manager:** a member of the `Manager` group. Sees all customers and orders in the organization, and manages products.
- **Sales:** a member of the `Sales` group. Sees the customers they own and their orders, and reads products.

New customers created through the API are owned by the user who created them. Existing customers without an owner are visible only to managers and admins until an owner is assigned in `/admin/`.

## API

- Interactive docs: `/api/docs/`. The OpenAPI schema is at `/api/schema/`.
- Sign in: `POST /api/v1/auth/token/` with `username` and `password`. Send the access token as `Authorization: Bearer <token>`. Refresh with `POST /api/v1/auth/token/refresh/`. Sign out with `POST /api/v1/auth/token/blacklist/`, which revokes the refresh token.
- Resources: `customers`, `products`, `orders`, `activities`, `attachments` and read-only `email-templates`, all under `/api/v1/`. Lists are paginated (`page_size` up to 100). Customers support `?search=` (name, email, phone) and `?owner=`; orders filter by `status`, `product`, `customer` and creation date (`created_after`, `created_before`).
- Summaries: `GET /api/v1/dashboard/` and `GET /api/v1/analytics/`.
- Who am I: `GET /api/v1/auth/me/` returns the username, role and organization.

## Activities, attachments and email

- **Timeline:** `/api/v1/activities/?customer=<id>` lists notes, calls, meetings, tasks and sent emails, newest first. Tasks can have a due date and be completed. The dashboard shows open and overdue tasks.
- **Attachments:** `POST /api/v1/customers/<id>/attachments/` with a multipart `file`. Download with `/api/v1/attachments/<id>/download/`.
- **Email:** `POST /api/v1/customers/<id>/send-email/` with `subject` and `body`, or a `template` id. Templates are managed in `/admin/`. The subject and body may use `{{ customer.name }}`, `{{ customer.email }}`, `{{ customer.phone }}`, `{{ user.username }}`, `{{ user.get_full_name }}`, `{{ user.first_name }}`, `{{ user.last_name }}` and `{{ user.email }}`, where `user` is the sender; nothing else is reachable, and other templates cannot be included or loaded. Sending happens in a Celery task, and each sent email is logged on the timeline.
- **History:** `GET /api/v1/customers/<id>/history/` lists every saved change to a customer, with the user who made it.

Run a worker to send email in the background:

```bash
celery -A crm worker -l info
```

## Analytics, caching and live updates

- **Analytics:** booked revenue (every order) and delivered revenue (delivered orders), conversion rate, monthly revenue, top customers and, for managers, a sales-rep leaderboard. Revenue comes from product prices.
- **Caching:** analytics and dashboard counts are cached per organization and role. Any save or delete of a customer, product, order, activity or attachment bumps the organization's version, so the next request sees fresh numbers. Recent orders are never cached.
- **Live orders:** connect to `ws://<host>/ws/orders/?token=<access token>` (use `wss://` over HTTPS). Each change arrives as `{"event": "order.updated" | "order.deleted", "order": {...}}`. Managers get every change in their organization, and reps get changes for their own customers. Messages are sent only after the change commits. Connections with a bad token, or from a user with no organization, are refused.

## Testing and quality

```bash
pytest --cov                 # tests with coverage (fails under 85%)
ruff check . && ruff format --check .
bandit -r core crm -x core/tests,core/migrations
cd frontend && npm run format:check && npm run lint && npm run typecheck && npm test
```

To run the lint and format checks on every commit, install the hooks once with `pre-commit install` (the frontend hooks need `npm ci` in `frontend/` first). `pre-commit run --all-files` checks the whole project.

The CI workflow in `.github/workflows/ci.yml` runs all of these, plus migration and schema checks, a production deployment checklist (`manage.py check --deploy`), and a dependency vulnerability scan (`pip-audit`).


## Known limitations

- The SPA keeps JWTs in `localStorage`, so a script injected into the page could read them. The safer design is httpOnly cookies.
- There is no sign-up, password reset or two-factor sign-in; accounts are created in `/admin/` or by `seed_demo`.
- Email templates and customer ownership are managed in `/admin/`, not in the React app.
- The live feed publishes order changes only.
- Each organization has its own data, but there are no per-organization settings or billing.
