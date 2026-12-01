# Datatrawl

A fully Dockerised scraping and data-intelligence platform: dynamic scrape jobs, strict user/admin RBAC,
CSV/JSON import, CSV/JSON/Excel/Parquet export, and a normalised PostgreSQL schema built for Pandas and ML.

| Service    | Tech                                              | Port (host)        |
|------------|---------------------------------------------------|--------------------|
| `frontend` | React + TS + Vite + Tailwind + TanStack Table, Nginx | 8080            |
| `backend`  | FastAPI, async SQLAlchemy, Pydantic v2, JWT       | 8000 (`/api/docs`) |
| `worker`   | Celery, httpx + BeautifulSoup, Playwright Chromium | –                 |
| `db`       | PostgreSQL 16 + PostGIS                           | 127.0.0.1:5432     |
| `redis`    | Redis 7 (broker + shared per-domain rate limit)   | –                  |
| `jupyter`  | optional, profile `ds`                            | 127.0.0.1:8888     |

## 1. Build and launch

```bash
cp .env.example .env
# edit .env: set POSTGRES_PASSWORD, JWT_SECRET (openssl rand -hex 32), seed passwords
docker compose build
docker compose up -d
docker compose ps          # wait until db, redis, backend, worker, frontend are "healthy"
```

The backend runs `alembic upgrade head` on every start, so the schema is created automatically.
The first build is slow because the worker image downloads Chromium.

## 2. Seed the database

```bash
docker compose exec backend python -m scripts.seed
```

Creates `admin@example.com` (admin) and `user@example.com` (standard user) using
`SEED_ADMIN_PASSWORD` / `SEED_USER_PASSWORD` from `.env`. Safe to re-run. **Change these passwords.**

Open http://localhost:8080 and sign in. Admins land on the Admin control center, users on My data and jobs.

## 3. Try it

1. Sign in as `user@example.com` -> **New scrape job**.
2. Keep source *Books to Scrape*, set category `Mystery`, max pages `2`, depth `2` -> **Start scraping**.
3. Watch the job go Queued -> Running -> Completed; rows appear in the table.
4. Export as Parquet, or import a CSV (columns like `name, city, zip, lat, lon, url` are auto-mapped).
5. Sign in as the admin: see every user, their job/record counts, and filter global data by user.

## 4. Database schema

- `users` - id (UUID), email, hashed_password, role (`user`/`admin`), is_active, created_at
- `scrape_jobs` - id, user_id, status, location_params / category_params / extra_factors (JSONB),
  records_found, progress, started_at, completed_at, error_log (+ name, source, created_at)
- `scraped_entities` - structured core columns, `raw_attributes` (JSONB), `content_hash`
  (unique per user), `data_quality_score` (0-1 weighted completeness), `scraped_at`, `is_imported`,
  and a Postgres-maintained `geom geography(Point,4326)` column with a GiST index (PostGIS).

`job_id` is NULL for imported rows. Deleting a job deletes its records.

## 5. Access control

| Action | User | Admin |
|---|---|---|
| Create jobs | yes | yes |
| View / edit / delete / import / export | only own jobs and records | everything |
| List users, change role, (de)activate | no (403) | yes (cannot demote/deactivate self) |
| Filter global data by `user_id` | ignored | yes |

Scoping is enforced server-side in one place (`services/query.py::DataFilters.apply`) and in the
job/entity lookups (`404` for other people's rows). The UI hides admin screens, but never relies on that.
Self-registration always creates a `user`.

## 6. Scraper notes

- **Sources** live in `worker/scraper/sources/`; subclass `BaseScraper`, implement `crawl()`, register in `registry.py`
  and add an entry to `backend/core/sources.py`.
- `books_toscrape` is the worked example (a public sandbox site). `generic_directory` takes a start URL and CSS selectors
  so you can point it at listings you are permitted to scrape.
- Politeness: rotating User-Agents, configurable delay enforced across workers via Redis, exponential backoff
  (honours `Retry-After`) on 429/502/503/504 and network errors.
- Dedup: `content_hash = sha256(title | canonical URL | city | postal)`; unique per user, so re-runs add only new rows.
- Always check a site's terms of service and robots.txt before scraping it.
- Progress is polled every 3 s by the UI while a job is active.

## 7. Connect a Jupyter notebook to PostgreSQL

**Option A - bundled container**

```bash
docker compose --profile ds up -d jupyter
```
Open http://localhost:8888 and enter the `JUPYTER_TOKEN` from `.env`. In a notebook:

```python
%pip install -q "sqlalchemy>=2" psycopg2-binary pyarrow
import os, pandas as pd
from sqlalchemy import create_engine

engine = create_engine(
    f"postgresql+psycopg2://{os.environ['PGUSER']}:{os.environ['PGPASSWORD']}@db:5432/{os.environ['PGDATABASE']}"
)

df = pd.read_sql("""
    SELECT category, city, rating, price_numeric, data_quality_score, scraped_at, raw_attributes
    FROM scraped_entities
    WHERE data_quality_score >= 0.4
""", engine)
df.describe()
```

**Option B - Jupyter on your machine** (Postgres is published on 127.0.0.1:5432)

```python
engine = create_engine("postgresql+psycopg2://datatrawl:<POSTGRES_PASSWORD>@localhost:5432/datatrawl")
```

**Option C - use an exported Parquet file**

```python
df = pd.read_parquet("datatrawl-20260101-120000.parquet")
df["raw_attributes"] = df["raw_attributes"].map(__import__("json").loads)
```

Geospatial example (PostGIS): `SELECT title FROM scraped_entities WHERE ST_DWithin(geom, ST_MakePoint(79.09, 21.15)::geography, 25000);`

For a read-only analyst login, create a Postgres role with `GRANT SELECT` on `scraped_entities` rather than sharing the app user.

## 8. Useful commands

```bash
docker compose logs -f worker                      # watch scraping
docker compose exec backend alembic current        # migration state
docker compose exec db psql -U datatrawl -d datatrawl
docker compose down                                # stop (data kept)
docker compose down -v                             # stop and DELETE all data
```

Frontend development with hot reload: `cd frontend && npm install && npm run dev` (proxies `/api` to localhost:8000).
Type-check: `npm run typecheck`.

## 9. Production checklist

Put TLS in front of Nginx, use strong secrets, restrict `CORS_ORIGINS`, stop publishing the DB port, take
`pg_dump` backups of the `pgdata` volume, and consider moving the JWT from localStorage to an httpOnly cookie.
