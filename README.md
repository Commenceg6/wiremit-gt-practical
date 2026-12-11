# Wiremit Transfer Service

[![CI](https://github.com/Commenceg6/wiremit-gt-practical/actions/workflows/ci.yml/badge.svg)](https://github.com/Commenceg6/wiremit-gt-practical/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

A first version of a USD transfer service, built for the Wiremit Graduate Trainee (Engineering) practical.
Customers send money to their saved recipients. The service calculates the fee, records the transfer, and tracks it through its lifecycle.

| | |
|---|---|
| **Stack** | Python 3.12 · FastAPI · PostgreSQL 16 · plain SQL (no ORM) · HTML/CSS/JavaScript · pytest · Docker Compose · GitHub Actions |
| **Primary focus** | Database design, data integrity and SQL reporting, plus a simple web page on top of the API |
| **Tests** | 51 automated tests, run against a real PostgreSQL database |

## Contents

1. [Quick start](#1-quick-start)
2. [Where I focused and why](#2-where-i-focused-and-why)
3. [Business rules](#3-business-rules)
4. [Database design](#4-database-design)
5. [SQL reports](#5-sql-reports)
6. [API reference](#6-api-reference)
7. [Fee calculation (Task 2)](#7-fee-calculation-task-2)
8. [Web page](#8-web-page)
9. [Testing](#9-testing)
10. [Continuous integration](#10-continuous-integration)
11. [Project structure](#11-project-structure)
12. [Decisions and assumptions](#12-decisions-and-assumptions)
13. [What I would do next](#13-what-i-would-do-next)
14. [Not finished](#14-not-finished)

---

## 1. Quick start

**You need:** Docker with Compose v2.

```bash
git clone https://github.com/Commenceg6/wiremit-gt-practical.git
cd wiremit-gt-practical

cp .env.example .env        # Windows PowerShell: copy .env.example .env
# Open .env and change the database password (both POSTGRES_PASSWORD and DB_PASSWORD)

docker compose up --build
```

On the first start, PostgreSQL loads `db/schema.sql` and `db/seed.sql` automatically.

| What | Address |
|---|---|
| Web page | http://localhost:8000 |
| Interactive API docs | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

**Useful commands**

| Task | Command |
|---|---|
| Run in the background | `docker compose up -d` |
| Stop | `docker compose down` |
| Reset to a fresh seeded database | `docker compose down -v` then `docker compose up --build` |
| Show the three report queries | `docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql` |

> `-v` deletes the database volume and everything in it.

**Settings** are read from environment variables. `.env` is git-ignored and must never be committed.

| Variable | Used for | Default in `.env.example` |
|---|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Creates the database container | `wiremit`, `wiremit`, `change-me-local-only` |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | How the API (and tests) connect | Compose sets these for the API |
| `API_PORT` | Port for the web page and API on your machine | `8000` |
| `DB_HOST_PORT` | Port for the database on your machine | `5432` |

**Troubleshooting**

| Problem | Fix |
|---|---|
| "port is already allocated" or `role "wiremit" does not exist` when running tests | Another PostgreSQL is using port 5432. Set `DB_HOST_PORT=5433` in `.env`, run `docker compose up -d db`, and set `DB_PORT=5433` when running tests. |
| "Docker Desktop is unable to start" | Start Docker Desktop and wait for "Engine running". On Windows, run `wsl --update` and check that virtualization is enabled. |
| Database won't start after changing the password | Run `docker compose down -v`, then start again. The password is stored when the volume is first created. |

---

## 2. Where I focused and why

The brief asks every task to work at a basic level, then to spend most time where I am strongest. All five endpoints, the fee fix, Docker and CI are complete. I put the extra time into two areas.

**Data (main focus).** This is a service that moves money, so the most important thing is that the data can never be wrong. I made PostgreSQL enforce the business rules itself, so bad records are rejected even if the API has a bug. The three reports are tested against known sample data.

**Web.** A small web page uses the API to create, view, filter and cancel transfers, so the service can be used without `curl`.

---

## 3. Business rules

| Rule | Value |
|---|---|
| Currency | USD |
| Minimum transfer | 10.00 |
| Maximum transfer | 1,000.00 |
| Fee | 3% of the amount |
| Minimum fee | 2.00 |
| Customer pays | amount + fee |
| Starting status | `PENDING` |
| Allowed statuses | `PENDING`, `PAID`, `FAILED`, `CANCELLED` |

Example: sending 100 costs a fee of 3.00, so the customer pays 103.00.

---

## 4. Database design

```mermaid
erDiagram
    CUSTOMERS ||--o{ RECIPIENTS : "saves"
    CUSTOMERS ||--o{ TRANSFERS : "sends"
    RECIPIENTS ||--o{ TRANSFERS : "receives"

    CUSTOMERS {
        bigint id PK
        text full_name
        text email
        text phone
        timestamptz created_at
    }
    RECIPIENTS {
        bigint id PK
        bigint customer_id FK
        text full_name
        text phone
        char country_code
        timestamptz created_at
    }
    TRANSFERS {
        bigint id PK
        bigint customer_id FK
        bigint recipient_id FK
        numeric amount
        numeric fee
        numeric total
        text status
        timestamptz created_at
        timestamptz updated_at
    }
```

Each customer has many recipients and many transfers. Each recipient belongs to exactly one customer. Each transfer has one customer and one recipient.

### Rules enforced by the database

| Mechanism | What it guarantees |
|---|---|
| Primary keys | Every row has a unique id |
| Foreign keys | Referenced customers and recipients exist |
| **Composite foreign key** `(recipient_id, customer_id)` | A transfer can only use a recipient that belongs to the same customer |
| Unique index on `lower(email)` | Emails are unique regardless of letter case |
| `CHECK` on `amount` | Between 10.00 and 1,000.00 |
| `CHECK` on `fee` | At least 2.00 |
| `CHECK` on `total` | Equals `amount + fee` |
| `CHECK` on `status` | Only the four allowed values |

**Why the composite foreign key matters.** A foreign key on `recipient_id` alone only proves the recipient exists. It would still allow one customer to send money to another customer's saved recipient. Referencing `(id, customer_id)` closes that gap in the database itself:

```sql
FOREIGN KEY (recipient_id, customer_id)
    REFERENCES recipients (id, customer_id)
```

**Money.** Amounts use `NUMERIC(12,2)` in PostgreSQL and `Decimal` in Python, never floating point. The API returns money as strings (for example `"103.00"`) so clients do not turn it into a float.

### Indexes

| Index | Definition | Serves |
|---|---|---|
| `customers_email_unique` | `lower(email)`, unique | Case-insensitive unique emails |
| `transfers_customer_created_idx` | `(customer_id, created_at DESC)` | A customer's newest transfers |
| `transfers_pending_idx` | `created_at` where `status = 'PENDING'` | Finding stuck transfers. It is a partial index, so it only holds pending rows and stays small |

### Sample data

| Table | Rows | Notes |
|---|---|---|
| customers | 4 | One has recipients but never sent, one has no recipients |
| recipients | 5 | Two for Tendai Moyo, two for Rudo Chikwanha, one for Farai Ndlovu |
| transfers | 11 | All four statuses, three pending over an hour old, two from last month |

Dates in the sample data are relative to the time the database is created, so the reports always have something to show.

---

## 5. SQL reports

The three queries are in [`db/queries.sql`](db/queries.sql).

| | Question | How it works |
|---|---|---|
| **(a)** | Which `PENDING` transfers are older than 1 hour? | Joins customers and recipients for names. Oldest first, because the longest wait needs attention first. |
| **(b)** | Total amount and fees per customer this month, highest first | Uses the calendar month in **Harare time**, so the result does not depend on the server's timezone. Counts `PAID` and `PENDING`. Excludes `FAILED` and `CANCELLED`, which moved no money. |
| **(c)** | Which customers have never sent a transfer? | Uses `NOT EXISTS`. `NOT IN` returns no rows at all if the subquery ever contains a `NULL`. |

Run them:

```bash
docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql
```

---

## 6. API reference

Interactive documentation is at http://localhost:8000/docs.

| Method | Endpoint | Success | Errors |
|---|---|---|---|
| GET | `/health` | `200` `{"status": "ok"}` | `503` if the database cannot be reached |
| POST | `/transfers` | `201` with the new transfer | `400` invalid amount, unknown customer or recipient, recipient belongs to someone else |
| GET | `/transfers/{id}` | `200` | `404` not found |
| PATCH | `/transfers/{id}/cancel` | `200` | `404` not found, `409` not `PENDING` |
| GET | `/customers/{id}/transfers?status=` | `200`, newest first | `400` invalid status, `404` customer not found |
| GET | `/customers` | `200` | |
| GET | `/customers/{id}/recipients` | `200` | |

The last two exist only to fill the web page's dropdowns.

Every error has the same shape:

```json
{"error": "Recipient 3 does not belong to customer 1."}
```

**Try it**

```bash
# Create a transfer (201)
curl -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
     -d '{"customerId": 1, "recipientId": 1, "amount": 100}'

# Invalid amount (400)
curl -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
     -d '{"customerId": 1, "recipientId": 1, "amount": 5}'

# Recipient 3 belongs to customer 2, not customer 1 (400)
curl -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
     -d '{"customerId": 1, "recipientId": 3, "amount": 50}'

curl localhost:8000/transfers/1                       # 200, or 404 if missing
curl -X PATCH localhost:8000/transfers/2/cancel       # 200 the first time, 409 after
curl 'localhost:8000/customers/1/transfers?status=PENDING'
```

An example response:

```json
{
  "id": 12,
  "customerId": 1,
  "recipientId": 1,
  "amount": "100.00",
  "fee": "3.00",
  "total": "103.00",
  "status": "PENDING",
  "createdAt": "2026-12-11T09:30:00+02:00",
  "updatedAt": "2026-12-11T09:30:00+02:00"
}
```

---

## 7. Fee calculation (Task 2)

The fix is in [`app/fees.py`](app/fees.py) and is used by `POST /transfers`.

| Problem in the original function | Fix |
|---|---|
| `amount * 0.3` is 30%, not 3% | Rate is `0.03` |
| `fee == 2` compares and throws the result away, so the minimum never applied | `max(fee, 2.00)` |
| `round(fee)` rounds to whole dollars (3.60 becomes 4) | Rounds to the cent |
| Floats cannot hold most cent values exactly, and Python's `round()` rounds halves to even | `Decimal` with `ROUND_HALF_UP` (2.265 becomes 2.27) |

Expected results from the brief, plus edge cases, are all in `tests/test_fees.py`:

| Amount | Fee | Why |
|---|---|---|
| 10.00 | 2.00 | 0.30 is below the minimum |
| 50.00 | 2.00 | 1.50 is below the minimum |
| 66.67 | 2.00 | 2.0001 rounds to 2.00 |
| 100.00 | 3.00 | 3% |
| 1000.00 | 30.00 | 3% |
| 66.84 | 2.01 | First amount where the fee exceeds the minimum |
| 120.00 | 3.60 | Cents are kept |
| 75.50 | 2.27 | 2.265 rounds half-up |

---

## 8. Web page

Open http://localhost:8000. It is plain HTML, CSS and JavaScript with no framework and no build step.

| You can | How |
|---|---|
| Switch customer | Dropdown at the top right |
| Send a transfer | Pick a recipient, enter an amount, click **Send transfer** |
| Filter transfers | Status dropdown above the table |
| Cancel a pending transfer | **Cancel** button, then confirm |

Things worth trying: send `75.50` (fee 2.27), send `5` (rejected), choose **Chipo Mutasa** (no recipients, so sending is disabled), cancel the same transfer twice.

Text from the API is always inserted with `textContent`, never `innerHTML`, so a name containing HTML is shown as text and cannot run as code.

---

## 9. Testing

51 tests cover the fee function, every endpoint, database constraints and the three reports. They run against a **real PostgreSQL database**, not mocks, so the constraints and SQL are tested for real.

| File | What it checks |
|---|---|
| `tests/test_fees.py` | Fee function: the five cases from the brief, edge cases, invalid input |
| `tests/test_api.py` | Every endpoint, including 201, 400, 404 and 409 cases |
| `tests/test_schema_and_queries.py` | Constraint violations, and the exact rows each report returns |

**Run them**

```bash
docker compose up -d db
docker compose exec db createdb -U wiremit wiremit_test

python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

DB_NAME=wiremit_test DB_USER=wiremit DB_PASSWORD=<password-from-.env> pytest -v
```

On Windows PowerShell, set the variables first:

```powershell
$env:DB_NAME="wiremit_test"
$env:DB_USER="wiremit"
$env:DB_PASSWORD="<password-from-.env>"
pytest -v
```

> **Warning:** the tests drop and recreate tables. Only point them at the dedicated `wiremit_test` database, never one you need to keep.

---

## 10. Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push.

| Job | Steps |
|---|---|
| **Lint and test** | Starts a PostgreSQL service container, runs the linter, runs all 51 tests |
| **Docker smoke test** | Builds the images, starts the full stack with `docker compose up --wait`, checks `/health`, a customer's transfers and the web page respond, then runs `queries.sql` |

---

## 11. Project structure

```
wiremit-gt-practical/
├── app/
│   ├── main.py            API endpoints, validation, error handling
│   ├── fees.py            Fee calculation
│   └── web/               index.html, styles.css, app.js
├── db/
│   ├── schema.sql         Tables, keys, constraints, indexes
│   ├── seed.sql           Sample data
│   └── queries.sql        The three reports
├── tests/                 Fee, API, database and report tests
├── .github/workflows/ci.yml
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── requirements.txt       Application dependencies
├── requirements-dev.txt   Test and lint dependencies
└── pyproject.toml         pytest and ruff settings
```

---

## 12. Decisions and assumptions

| Topic | Decision |
|---|---|
| **Rules in the database** | Critical rules are enforced by PostgreSQL as well as the API, as a second layer of protection. |
| **Race-safe cancel** | One statement, `UPDATE transfers SET status = 'CANCELLED', updated_at = now() WHERE id = <id> AND status = 'PENDING'`. Two simultaneous cancels cannot both succeed. If no row changes, a lookup decides between `404` and `409`. |
| **No ORM** | Plain SQL keeps the queries easy to read and the same style as `queries.sql`. |
| **Status as `TEXT` plus `CHECK`** | Still enforced, but easier to extend than a PostgreSQL `ENUM`. |
| **400 vs 404** | A customer or recipient id in the request body that does not exist is invalid input (`400`, as the brief says). A missing id in the URL is `404`. |
| **Validation errors return `400`** | FastAPI's default is `422`; the brief asks for `400`. |
| **Amounts** | Accepted as a number or string with at most 2 decimal places. 10.00 and 1,000.00 are both allowed. |
| **Report (b)** | Calendar month in Harare time. Counts `PAID` and `PENDING` only. |
| **Sample data dates** | Relative to when the database is created. |
| **Startup without a database** | The API still starts, and `/health` returns `503`, instead of crashing in a restart loop. |
| **Scope** | The web page is a staff-style tool with a customer picker. There is no authentication, because the brief does not ask for it. |

---

## 13. What I would do next

1. **Authentication and authorization**, so customers only see and cancel their own transfers.
2. **Idempotency keys** on `POST /transfers`, so a retry after a timeout cannot create a duplicate.
3. **Database migrations** (for example Alembic or Flyway) instead of a single `schema.sql`.
4. **A status-history table**, so every change to a transfer can be audited.
5. **A reports page** in the web app, with a month picker.
6. **Endpoints to create customers and recipients.** Today they come from the sample data only.

---

## 14. Not finished

Everything in the brief is done. Not built, on purpose: authentication, creating customers or recipients through the API, and payout handling (moving a transfer from `PENDING` to `PAID` or `FAILED`).

---

**Author:** Commence Goredema · [GitHub](https://github.com/Commenceg6) · [Repository](https://github.com/Commenceg6/wiremit-gt-practical)
