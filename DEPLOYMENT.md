# Deploying EvalGuard

EvalGuard runs on a single host with Docker Compose. One command starts the
database, applies migrations, and runs the API, the background worker and
the web dashboard.

```text
browser ──► web (nginx :8080) ──/api/──► api (uvicorn :8000) ──► db (PostgreSQL 17)
                                                 ▲
                                    worker ──────┘  (claims jobs from the database)
```

Only the `web` container publishes a port. PostgreSQL and the API are reachable
on the internal Docker network only.

## Requirements

- Docker Engine with the Compose plugin (v2+)
- About 1 GB of disk for the images, plus database storage

## First start

1. Create the environment file and set a strong database password:

   ```powershell
   Copy-Item .env.prod.example .env.prod
   ```

   Edit `.env.prod`: set `POSTGRES_PASSWORD`, and model provider keys
   (`GEMINI_API_KEY`, `GROQ_API_KEY`) if you use them. `.env.prod` is ignored by
   Git; never commit it.

2. Build and start everything:

   ```powershell
   docker compose -f compose.prod.yaml --env-file .env.prod up -d --build
   ```

   Startup order: `db` (healthy) → `migrate` (runs `alembic upgrade head`, then
   exits) → `api` and `worker` → `web` (once the API is healthy).

3. Create the first admin API key (printed once; store it in a password manager):

   ```powershell
   docker compose -f compose.prod.yaml --env-file .env.prod exec api python -m app.security create-key --name "Admin" --role admin
   ```

4. Open `http://127.0.0.1:8080`, go to **Settings → API key**, and paste the key.

Check status with `docker compose -f compose.prod.yaml --env-file .env.prod ps`.
Expected: `db`, `api` and `web` healthy, `worker` up, `migrate` exited (0).

## Exposing it on a network

By default the dashboard listens on `127.0.0.1` only. To serve other machines,
put a TLS-terminating reverse proxy (for example Caddy or nginx with a
certificate) in front of port 8080, or set `EVALGUARD_HTTP_BIND=0.0.0.0` only on
a firewalled network. API keys travel in request headers, so use HTTPS for any
non-local access.

## Local models (optional)

```powershell
docker compose -f compose.prod.yaml --env-file .env.prod --profile ollama up -d
docker compose -f compose.prod.yaml --env-file .env.prod exec ollama ollama pull qwen2.5:7b
docker compose -f compose.prod.yaml --env-file .env.prod exec ollama ollama pull nomic-embed-text
```

`OLLAMA_BASE_URL=http://ollama:11434` (the default in `.env.prod.example`)
points the API and worker at this container. Register models in the dashboard
with provider **Ollama** and the pulled model name.

## Scaling workers

Workers coordinate through the database (`FOR UPDATE SKIP LOCKED`), so you can
run several:

```powershell
docker compose -f compose.prod.yaml --env-file .env.prod up -d --scale worker=3
```

Each worker also runs `WORKER_CONCURRENCY` threads (default 4). Stopping a
worker lets in-flight jobs finish for up to `WORKER_SHUTDOWN_TIMEOUT_SECONDS`;
anything still running is recovered automatically when its lease expires.

## Backups

Back up the database to a file on the host:

```powershell
docker compose -f compose.prod.yaml --env-file .env.prod exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom' > evalguard-backup.dump
```

Restore into a fresh stack (stop `api` and `worker` first):

```powershell
docker compose -f compose.prod.yaml --env-file .env.prod stop api worker
Get-Content evalguard-backup.dump -AsByteStream -Raw | docker compose -f compose.prod.yaml --env-file .env.prod exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists'
docker compose -f compose.prod.yaml --env-file .env.prod start api worker
```

Test a restore before you rely on the backups. `*.dump` files are ignored by Git.

## Upgrading

```powershell
git pull
docker compose -f compose.prod.yaml --env-file .env.prod up -d --build
```

The `migrate` service applies new migrations before the new API and worker
containers start. Take a backup first.

## Rate limiting and request ids

nginx limits each client IP to 20 API requests per second (bursts up to 40)
and answers excess requests with HTTP 429 and a JSON error. Adjust
`limit_req_zone` / `limit_req` in `frontend/nginx.conf` and rebuild the web
image to change it. Behind another reverse proxy, configure nginx `real_ip`
so limits apply per real client.

Every API response carries an `X-Request-ID` header (a caller-supplied id is
reused if well-formed) and every error body includes `request_id`. Search the
API logs for that id to follow one request:

```powershell
docker compose -f compose.prod.yaml --env-file .env.prod logs api | Select-String "<request-id>"
```

`LOG_FORMAT=json` (the default in `.env.prod.example`) prints one JSON object
per line with `ts`, `level`, `logger`, `message` and `request_id`.

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request: backend tests
against PostgreSQL 17 (including a migration test on a fresh database and
`alembic check`), frontend lint, type-check, tests and build, Docker image
builds, and an informational dependency audit (pip-audit, npm audit).

## Logs and troubleshooting

```powershell
docker compose -f compose.prod.yaml --env-file .env.prod logs -f api worker
```

- `migrate` exited with an error: check database credentials in `.env.prod`.
- Dashboard shows "Add a valid API key in Settings": the browser has no key or
  the key was revoked.
- Jobs fail with `LLMConnectionError`: the model provider is unreachable (for
  Ollama, start the `ollama` profile and pull the model).

## Stopping and removing

```powershell
docker compose -f compose.prod.yaml --env-file .env.prod down        # keeps data
docker compose -f compose.prod.yaml --env-file .env.prod down -v     # also deletes the database volume
```
