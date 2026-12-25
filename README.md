# SupportDesk

A full-stack IT help desk built with Flask, SQLAlchemy, React, Vite and Recharts. The public workspace includes 128 fictional requests. A visitor can explore the read-only dashboard or start a separate editable sandbox. Use fictional data only.

![SupportDesk dashboard](docs/dashboard.png)

## Architecture

Chrome runs the React/Vite interface. Flask serves the compiled assets locally, or Nginx serves them and proxies the same-origin API in Compose. Flask verifies JWTs, resolves the active workspace and role, then uses SQLAlchemy for scoped queries against SQLite or PostgreSQL. The service module computes targets, matches articles and looks for similar open requests. Only approved edits reach ticket write endpoints.

### Assisted triage

- Open any ticket in the demo and expand the recommended article for troubleshooting steps. The demo and sandbox run entirely on **local rules**.
- While drafting, title and description trigger a debounced analysis. The rules score phrases across five topics, then check impact phrases such as “all users” and “cannot work”. Ambiguous text defaults to Software and Medium with a low-confidence warning.
- **Use suggestions in form** copies category, priority and any suggested technician into editable fields. Review before creating or saving. Selecting **Auto** on creation authorizes local categorization when submitting. Existing tickets never change on analysis.
- Administrators see the active technician with the fewest unresolved assignments. Ties go to the lowest ID. Up to three possible duplicates are shown from unresolved tickets visible to the viewer. The matcher uses token-set Jaccard similarity of at least 65% for titles or descriptions. It never merges tickets.
- The bell shows the ten latest visible events, excluding internal notes for employees. The unread count excludes your own changes. Marking as read stores a per-person cursor in this browser tab. Visible tabs refresh every minute. There is no email or push delivery.

### Optional LLM classification

Leave the following server environment variables unset for offline use. Setting all three enables an explicit **Ask LLM using labels only** action for signed-in private administrators. Using a provider may incur charges. No credentials are bundled.

| Variable | Purpose |
| --- | --- |
| LLM_URL | Trusted HTTPS chat completions endpoint |
| LLM_MODEL | Provider model identifier |
| LLM_KEY | Server-side bearer credential |

The adapter passes only predefined topic and impact labels alongside a fixed instruction. User text, names, contact details, IDs, notes and history never enter the provider prompt. The adapter accepts only known category and priority values in a JSON object from the first message. The four-second socket timeout, malformed responses or invalid labels trigger the labeled local fallback. Guidance, duplicates and workload remain local. LLM classification was tested with mock responses only.

### Service targets

| Priority | First response | Resolution |
| --- | --- | --- |
| Critical | 15 min | 4 h |
| High | 1 h | 8 h |
| Medium | 4 h | 24 h |
| Low | 8 h | 72 h |

Override individual pairs in minutes and restart Flask.

```sh
export SLA_MINUTES='{"Critical":[10,120],"High":[30,360]}'
```

Deadlines use continuous time from creation, including weekends. Current priority and configuration apply retroactively. The final 20% of an unfinished target is **Due soon**. Once past the deadline, it is **Overdue**. A late completion or resolution without a staff response is a miss. Reopening clears the resolution timestamp. Compliance divides met targets by met, missed and overdue targets, separately for response and resolution. Ongoing targets within budget are excluded. The dashboard counts each at-risk ticket once, with overdue taking precedence. Click a count to inspect the queue or SLA compliance to read current policy.

## Local setup

Use Python 3.9+ and Node 24. From the project directory run the following commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
npm run build
flask --app app run --port 5050
```

Open [SupportDesk](http://127.0.0.1:5050). For React development, keep Flask running and use `npm run dev` in a second terminal. Vite proxies API requests to Flask. Rebuild after UI changes to update the Flask preview.

### Database and configuration

- In development without `DATABASE_URL`, Flask creates `instance/support.db` using SQLite. An ephemeral signing key invalidates sessions when the server restarts.
- For PostgreSQL set `DATABASE_URL` to a connection string beginning with `postgresql+psycopg://` or `postgresql://`. Use a dedicated empty database and supply credentials through your environment or hosting secret manager. A configured connection error stops startup to avoid silently switching databases.
- Set `SECRET_KEY` to a persistent random secret of at least 32 characters for PostgreSQL or any hosted instance. Generate one with `python -c 'import secrets; print(secrets.token_urlsafe(48))'`. Keep it out of source control.
- The app creates missing tables and seeds the public workspace on first startup. Initialize once before scaling to multiple processes. Existing schemas require explicit migrations when models change.

### Try a workflow

1. Start a sandbox. Choose Employee from the role selector, then create a VPN ticket.
2. Switch to Admin. Find the ticket and assign it to Jordan Lee, the initial Technician persona.
3. Switch to Technician, update the status, add an internal note, then post a public comment and resolve the ticket.
4. Return to Employee to verify the comment and resolution. Internal notes stay hidden. The bell opens recent activity.
5. As Admin, open Reports to inspect trends, workload and CSV export. The date selector controls the trend chart. Totals and averages use all visible tickets.

The sandbox role selector uses the first active account in each role. Visitors have full control inside their sandbox. Each sandbox expires 24 hours after creation. Temporary storage resets may remove it sooner. Tokens live in session storage and closing the tab can end access. Expiration is enforced on the server. Creating a sandbox also purges expired spaces. Schedule `flask --app app cleanup` hourly to reclaim data during idle periods.

### Private accounts

Run `flask --app app bootstrap admin@example.invalid` and enter a unique password of at least 12 characters at the prompt. Use **Sign in** on the demo sidebar. Private data lives in a separate workspace. Admins can add users, change roles and deactivate accounts. Reassign a technician's tickets before changing their access. Private tokens last eight hours. Signing out clears the browser token. Access changes invalidate outstanding tokens for the affected account.

| Role | Access |
| --- | --- |
| Admin | All workspace tickets, edits, assignment, deletion, comments, notes, user administration and reports |
| Technician | Assigned tickets, status changes, comments, internal notes and scoped reports |
| Employee | Create tickets, read own requests and add public comments |

## REST API and data model

- `app.py` contains the Flask factory, relational models, seed data, CLI and REST routes. Spaces contain users and tickets. Entries reference a ticket and an author. All authenticated queries derive scope from a signed token and the active database user.
- `src.jsx` contains the React interface. Search, sorting, filtering and analytics run on the permission-scoped ticket list. The five troubleshooting articles are static. Times are stored as UTC and displayed in the browser's time zone. Response time measures creation to first public staff reply by someone other than the requester. Resolution time uses the latest resolution of currently resolved tickets. Missing values are excluded.
- `style.css` handles responsive layout, including mobile ticket cards.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | /api/login, /api/sandbox, /api/switch | Private login, new sandbox or sandbox role switch |
| POST | /api/assist | Analyze title and description. Optional id excludes the current ticket. Optional refine requests private administrator LLM classification. |
| GET | /api/state | Current user, visible people, categories, articles and recent activity |
| GET, POST | /api/tickets | List or create tickets |
| GET, PATCH, DELETE | /api/tickets/&lt;id&gt; | Inspect history, update fields or delete |
| POST | /api/tickets/&lt;id&gt; | Add a Comment or internal Note with kind and body |
| POST, PATCH | /api/users, /api/users/&lt;id&gt; | Create or change access |
| GET | /api/export | Scoped CSV download |

Send JSON and an Authorization header using the Bearer scheme. Anonymous reads use the fictional demo. The API limits request size to 32 KiB, applies per-IP rate limits, and caps workspaces at 100 users and 2,000 tickets each. The sandbox pool permits 100 active sandboxes. Rate counters default to process memory. For shared limits configure `LIMITER_URI` with a shared storage backend and install its driver.

Ticket JSON includes response and resolution objects under `sla`, each with a UTC deadline and status. CSV includes both SLA statuses. Creating a ticket requires title, description, priority and category, with optional assigned technician ID for admins. Updates accept only role-appropriate fields. Typical errors include 400 for invalid input, 401 for invalid sessions, 403 for disallowed actions, 404 for inaccessible tickets, 413 for oversized requests and 429 for throttling. Login is limited to six attempts per minute, sandbox creation to four per hour, and analysis to 25 calls per minute per IP.

Example read-only analysis against the local preview follows.

```sh
curl -s http://127.0.0.1:5050/api/assist \
  -H 'Content-Type: application/json' \
  -d '{"title":"VPN unavailable","description":"All users are unable to connect"}'
```

## Render Free portfolio preview

Use a **Web Service** with the **Python 3** native runtime and **Free** instance type. Use the directory containing app.py as the service root. A single Flask service serves the Vite build and API on the same origin. No separate database, Docker image, Node service or paid API key is needed. This is a disposable demonstration. Keep real employee and business information out of it.

**Build command**

```sh
python -m pip install -r requirements.txt && npm ci --include=dev && npm run build
```

**Start command**

```sh
gunicorn --bind "0.0.0.0:$PORT" --workers 1 --threads 4 --timeout 60 'app:create_app()'
```

**Environment settings**

| Variable | Value |
| --- | --- |
| SUPPORTDESK_ENV | `portfolio` |
| SECRET_KEY | Generate a unique secret using `python -c 'import secrets; print(secrets.token_hex(48))'` and store the output only in the Render environment. Never put it in Git or a Vite variable. |
| TRUST_ONE_PROXY | `1` behind the Render proxy. This trusts the rightmost forwarded client address for rate limiting. Verify proxy behavior before sharing the link. |
| PYTHON_VERSION | `3.12.12` for a reproducible Python runtime |
| NODE_VERSION | `24.15.0` for npm and Vite |

Render supplies PORT. Leave DATABASE_URL, FLASK_DEBUG, LIMITER_URI and all LLM variables unset. Keep the default single worker for SQLite initialization and in-process rate limits. With this configuration private account bootstrap, login and external inference are disabled. Hosted modes refuse to start with debug enabled or a missing or obviously weak signing secret. The secret must still be randomly generated. Use a separate secret for every deployment.

**Health check**

Set the HTTP health check path to `/healthz` in the web service settings. The endpoint reads the demo workspace from the database, requires no token and returns HTTP 200 with `{"status":"ok"}` when ready or HTTP 503 on a database failure. Health probes do not consume visitor request limits. After a future deployment, substitute the actual hostname in the following command.

```sh
curl -fsS https://YOUR-SERVICE.onrender.com/healthz
```

Then verify the dashboard loads 128 fictional tickets and that a sandbox edit leaves the public view unchanged. Test separate visitors to confirm the host forwards distinct client addresses. Local proxy-header tests cannot establish the live forwarding chain.

**Storage and cold starts**

The Flask factory creates `instance/portfolio.db` and seeds an empty demo at startup. Restarting the app against the same file retains existing rows without duplicating the demo. Render Free can spin down after 15 minutes of inactivity. Spin-down, restarts and redeployments discard ephemeral files, including sandbox data, and the next startup creates fresh fictional data. Sandbox access lasts at most 24 hours. In-memory throttling counters also reset when the process restarts. Use PostgreSQL production mode for durable data.

See Render’s [free service limitations](https://render.com/docs/free), [web service settings](https://render.com/docs/web-services), [native runtimes](https://render.com/docs/native-runtimes) and [HTTP health checks](https://render.com/docs/health-checks).

## Publication checklist

- Run `git status --short --untracked-files=all` and inspect `git diff --cached` before committing. Ignore rules do not remove files already tracked.
- Keep local configuration, keys, database files, service logs, screenshots from tests, virtual environments, dependency directories, caches and generated builds out of the index. The intended dashboard image under docs contains fictional data only.
- Run the checks below. Use a fresh test database and keep development credentials separate from hosting credentials.

## Docker Compose

Docker Engine with Compose v2 is required. Supply independent high-entropy values via your shell or an ignored local environment file. Use a hexadecimal database password because it is interpolated into the database URI. Retain it for the lifetime of the volume.

```sh
export SECRET_KEY="$(openssl rand -hex 32)"
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Open [the Compose preview](http://127.0.0.1:8080). The frontend image contains the Vite build and Nginx. The backend uses Gunicorn with one threaded worker and connects to PostgreSQL 17 on the internal network. Only the loopback frontend port is published. PostgreSQL data persists in the pgdata volume. Use `docker compose exec backend flask --app app bootstrap admin@example.invalid` for a private administrator and `docker compose down` to stop the stack.

Production mode requires `SUPPORTDESK_ENV=production`, PostgreSQL, a strong persistent signing key and debug mode off. The Compose proxy overwrites the forwarding header. Enable `TRUST_ONE_PROXY=1` only behind a single trusted reverse proxy with no direct backend access. Before external hosting, configure HTTPS, scheduled cleanup, database backups, schema migrations and shared rate counters for multiple workers. Keep provider secrets out of Vite variables. Public portfolio instances should leave the LLM settings unset.

## Verification and scope

```sh
python -m pytest -q
python -m pip install ruff==0.17.8
ruff check app.py service.py test_app.py
ruff format --check app.py service.py test_app.py
npx prettier --check src.jsx features.jsx smoke.mjs style.css vite.config.js index.html
npm run build
node smoke.mjs
```

The default API tests use in-memory SQLite. Both database runs also verify portfolio startup against a temporary SQLite file. For PostgreSQL set `TEST_DATABASE_URL` to a **fresh disposable** database with a `postgresql+psycopg://` URL. Tests create persistent fixtures and require a clean database per run. The smoke test requires installed Google Chrome and the running Flask preview. It creates one sandbox and saves local screenshots under instance/.

| Local check | Result |
| --- | --- |
| SQLite and temporary PostgreSQL 19.0 | 13 passed on each engine |
| Vite production build, Ruff lint and formatting, Prettier | Passed. Vite reported a bundle size warning. |
| Portfolio rehearsal | Clean npm install, local Gunicorn on loopback, HTTP 200 from /healthz and Chrome smoke test passed. Local Python 3.9.6 and Node 24.15.0 were used. The Render environment was not run. |
| Chrome at 320, 390, 768, 1024 and 1440 CSS pixels | Passed for dashboard, reports, knowledge base, users, ticket list, new/edit forms and detail layout |
| Chrome workflow | Passed for demo guidance, read notifications, CSV download, sandbox creation, editing, role switch, suggestion approval and mobile comment posting |
| Provider | Mocked request contract and timeout fallback passed. No live provider call |
| Compose and GitHub Actions | YAML parsed locally. Docker CLI and Compose unavailable. No Docker images built, containers started or hosted workflow run |

The CI workflow runs Ruff, SQLite and PostgreSQL 17 tests, frontend formatting, Vite build and Docker Compose build checks. Local PostgreSQL verification used a different version. Browser tests cover representative flows in desktop Chrome with mobile viewport emulation. Physical mobile devices, other browser engines, concurrent load and external hosting have not been verified.
