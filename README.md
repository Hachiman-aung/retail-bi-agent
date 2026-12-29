# Retail BI Agent (demo)

A small retail analytics app built as a portfolio project:

- **Dashboard**: revenue, orders, units, gross profit, charts, CSV export
- **Inventory risk**: stock-out / reorder flags with the reason shown for every row
- **Ask the data**: a chat assistant that answers questions by running a fixed set of approved reports

All data is **synthetic**. There is no real company or customer data in this repo.

```
React + Vite  ->  FastAPI  ->  PostgreSQL (read-only account)
                     |
                     +--> LLM provider (optional: OpenAI or Anthropic). Works offline in "mock" mode.
```

## Quick start (Docker)

Requirements: Docker Desktop (or Docker Engine + Compose v2).

```bash
cp .env.example .env          # optional: defaults work as-is
docker compose up --build
```

First start takes a minute: Postgres starts, the `seed` job loads about 85,000 synthetic sale lines, then the API and UI start.

| What | URL |
|------|-----|
| App | http://localhost:5173 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

Stop with `Ctrl+C`; remove containers and data with `docker compose down -v`.

**Demo-style build** (nginx serving the built UI on port 8080, needs Compose 2.24+):

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build
```

### Turn on the AI assistant (optional)

Without a key the assistant runs in **basic mode** (keyword router + template sentences). To use a model, edit `.env`:

```bash
LLM_PROVIDER=anthropic          # or: openai
ANTHROPIC_API_KEY=your-key      # or OPENAI_API_KEY
```

then `docker compose up -d --force-recreate backend`. Keys live only in the backend container; the browser never sees them.
Model names are configurable (`ANTHROPIC_MODEL`, `OPENAI_MODEL`).

## Run without Docker

Backend (Python 3.11+):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                    # uses a local SQLite file
python -m app.db.seed                                   # creates tables + loads demo data
uvicorn app.main:app --reload                           # http://localhost:8000
```

Frontend (Node 20+), in a second terminal:

```bash
cd frontend
npm install
npm run dev                                             # http://localhost:5173 (proxies /api to :8000)
```

## Tests

```bash
cd backend  && pytest            # API, inventory rules, assistant safety, CSV
cd frontend && npm test          # components: loading / error / empty states, filters, assistant
cd frontend && npm run typecheck
```

> The backend tests use a tiny hand-made dataset (revenue 50, 4 orders, ...) so every expected number can be checked by hand.

## How the assistant works

```
question -> classify (LLM or offline router) -> strict ToolCall schema -> validate branch/category/dates
         -> run ONE fixed, parameterised query -> explain using only the computed rows
```

- It can pick only 5 tools: `get_sales_summary`, `get_top_products`, `compare_branches`, `get_sales_trend`, `get_inventory_risks`.
- The model **never writes SQL** and never sees the database; it sees only the computed result rows.
- Unknown tools, out-of-range arguments, unknown branches/categories are rejected and no query runs.
- Questions it can't answer ("why did sales drop?", "delete...", "place an order") get an explanation instead of a guess.
- If the LLM is down at step 1 you get a clear error; if it fails at step 4 you still get the numbers with a basic summary.
- The API connects to Postgres as `retail_ro`, a read-only role, so even a bug cannot modify data.
- Rate limit: 20 questions/minute per IP (in-memory, single process). Questions are not written to logs.

## Inventory rules

```
avg daily units  = units sold in last 30 days of data / 30
lead-time demand = avg daily units x lead time days
reorder point    = lead-time demand + safety stock

STOCKOUT_RISK     stock <= lead-time demand
REORDER_SOON      stock <= reorder point
OK                otherwise
INSUFFICIENT_DATA no sales in the window
```

Simple planning rules, not a forecast. "As of" is the last day with sales data, so the demo is stable.

## API (all under `/api/v1`)

| Endpoint | Purpose |
|----------|---------|
| `GET /meta` | branches, categories, data period, assistant mode |
| `GET /dashboard/summary` | KPIs + trend + top products + branch revenue |
| `GET /analytics/top-products` `/sales-trend` `/branch-comparison` | individual reports |
| `GET /inventory/risks` | paginated risk table (`status`, `branch_id`, `category`, `limit`, `offset`) |
| `POST /assistant/ask` | `{ "question": "...", "filters": {...} }` |
| `GET /reports/sales.csv` `/inventory.csv` | CSV exports using the same filters |

Filters: `start_date`, `end_date` (YYYY-MM-DD, inclusive, max 400 days), `branch_id`, `category`.
Errors always look like `{"error": {"code", "message", "request_id"}}`.

## Project layout

```
backend/app/
  api/routes/      HTTP endpoints          services/    SQL queries + inventory rules
  agent/           tools, LLM adapter,     db/          models, generator, seed script
                   offline router          schemas/     request/response models
  core/            config, errors, rate limit
backend/tests/     pytest
frontend/src/      pages, components, API client, tests
db/init/           creates the read-only Postgres role
data/README.md     how the synthetic data is made
docker-compose.yml, docker-compose.prod.yml, .env.example
```

## Known limitations (be upfront about these in interviews)

- Synthetic data; money is stored as floats (use Decimal/integers for real money).
- Inventory "as of" is the last sales date, not live stock.
- No login. It is labelled demo mode. Real use needs authentication and per-user branch access.
- Tables are created with `create_all`, not migrations (Alembic is the next step).
- Rate limiting is in-memory; use Redis or a gateway for several instances.
- Relative dates such as "last month" are resolved against the latest data date.
- `npm install` creates a `package-lock.json` on first run; commit it, then switch the Dockerfile to `npm ci`.

## Troubleshooting

- **UI says it cannot reach the server**: check `docker compose ps`; the backend starts after the seed job finishes.
- **Want fresh data**: `docker compose run --rm seed python -m app.db.seed --force`.
- **Changed DB passwords after first run**: the role is created only once. Run `docker compose down -v` and start again.
- **Port already in use**: change the left side of the `ports:` mappings in `docker-compose.yml`.
